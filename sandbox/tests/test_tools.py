"""Synthetic, offline acceptance. No user documents or credentials."""

import csv
import hashlib
import json
import os
import subprocess
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path("/opt/toolchain")


def run(*args):
    return subprocess.check_output(args, text=True, timeout=40).strip()


@pytest.fixture(autouse=True)
def project(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT))
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_inventory(monkeypatch):
    import probe

    expected = json.loads((ROOT / "inventory/versions.json").read_text())
    assert os.getuid() != 0 and not os.access(ROOT / "inventory", os.W_OK)
    assert (
        os.getenv("PIP_NO_INDEX") == "1"
        and run("npm", "config", "get", "offline") == "true"
    )
    assert not os.access("/workspace/input", os.W_OK)
    assert not Path("/var/run/docker.sock").exists()
    assert json.loads((ROOT / "inventory/sbom.json").read_text()) == probe.sbom(
        expected
    )
    assert expected == probe.inventory()
    assert expected["tools"]["codex"] == "codex-cli 0.177.0"
    assert "Ubuntu 24.04" in Path("/etc/os-release").read_text()
    assert "--ephemeral" in run("codex", "exec", "--help")
    assert all(expected["skills"].values())
    # Remove only OCR from the candidate and exercise the actual missing command path.
    monkeypatch.setitem(probe.SPEC["commands"], "ocr", ["missing-tesseract"])
    degraded = probe.inventory()
    assert degraded["tools"]["ocr"] is None
    assert degraded["skills"] == {**expected["skills"], "ocr-extract": False}


def test_skills():
    spec = json.loads((ROOT / "toolchain.json").read_text())
    folder = Path("/qa/skills")
    assert {p.name for p in folder.iterdir() if p.is_dir()} == set(spec["skills"])
    for skill, required in spec["skills"].items():
        doc = (folder / skill / "SKILL.md").read_text()
        header, body = doc.split("---\n")[1:]
        assert header.startswith(f"name: {skill}\ndescription: ")
        assert "version:" in header and "/workspace/output" in body
        assert all(f"`{tool}`" in body for tool in required)


def test_project_check():
    run("git", "init", "-q")
    Path("total.py").write_text("def total(items): return sum(items)\n")
    Path("test_total.py").write_text(
        "from total import total\ndef test_sum(): assert total([10,15])==25\n"
    )
    run("python", "-m", "pytest", "-q", "test_total.py")
    Path("package.json").write_text('{"scripts":{"test":"node main.js"}}')
    Path("main.js").write_text("require('node:assert').equal(10+15,25)")
    run("npm", "test")
    Path("Total.java").write_text(
        "class Total {public static void main(String[] a){System.out.println(10+15);}}"
    )
    run("javac", "Total.java")
    assert run("java", "Total") == "25"
    Path("total.cpp").write_text("#include <iostream>\nint main(){std::cout<<10+15;}")
    run("g++", "total.cpp", "-o", "total")
    assert run("./total") == "25"
    assert "main.js" in run("git", "status", "--short")


def convert(source, fmt):
    target = Path(fmt)
    target.mkdir(exist_ok=True)
    result = target / source.with_suffix("." + fmt).name
    assert not result.exists()
    run(
        "soffice",
        "-env:UserInstallation=" + Path("profile").absolute().as_uri(),
        "--headless",
        "--convert-to",
        fmt,
        "--outdir",
        target,
        source,
    )
    assert result.stat().st_size > 0
    return result


def check_pdf(path, labels):
    from pypdf import PdfReader

    result = convert(path, "pdf")
    assert len(PdfReader(result).pages) == len(labels)
    run("pdftoppm", "-scale-to", "800", "-png", result, "page")
    for index, label in enumerate(labels, 1):
        text = run("pdftotext", "-f", str(index), "-l", str(index), result, "-")
        assert label in "".join(text.split())
        with Image.open(f"page-{index}.png") as page:
            assert page.convert("L").getextrema()[0] < 100
    from office import inspect_file

    for artifact in (path, result):
        receipt = inspect_file(artifact.parent, artifact.name, 1024**2)
        assert receipt["sha256"] == hashlib.sha256(artifact.read_bytes()).hexdigest()
    return result


def test_invalid_outputs(project):
    import zipfile

    from office import inspect_file

    with zipfile.ZipFile("bad.xlsx", "w") as archive:
        archive.writestr("word/document.xml", "wrong format")
    with zipfile.ZipFile("fake.xlsx", "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("xl/workbook.xml", "<document/>")
    with pytest.raises(ValueError, match="XML"):
        inspect_file(project, "fake.xlsx", 4096)
    Path("link.xlsx").symlink_to("bad.xlsx")
    with pytest.raises(OSError):
        inspect_file(project, "link.xlsx", 4096)
    with pytest.raises(ValueError, match="size"):
        inspect_file(project, "bad.xlsx", 1)
    with pytest.raises(ValueError, match="archive"):
        inspect_file(project, "bad.xlsx", 4096)
    with pytest.raises(ValueError, match="name"):
        inspect_file(project, "../bad.xlsx", 4096)


def test_workbook():
    from openpyxl import Workbook, load_workbook

    Path("input.csv").write_text("金额\n10\n15\n")
    book = Workbook()
    sheet = book.active
    with open("input.csv") as stream:
        rows = csv.reader(stream)
        sheet.append(next(rows))
        for row in rows:
            sheet.append([int(row[0])])
    sheet["A4"] = "=SUM(A2:A3)"
    sheet.column_dimensions["A"].width = 24
    path = Path("summary.xlsx")
    book.save(path)
    result = convert(path, "xlsx")
    assert load_workbook(result).active["A4"].value == "=SUM(A2:A3)"
    assert load_workbook(result, data_only=True).active["A4"].value == 25
    check_pdf(result, ["金额"])


def test_document():
    from docx import Document

    doc = Document()
    doc.add_paragraph("中文报告")
    path = Path("report.docx")
    doc.save(path)
    assert Document(path).paragraphs[0].text == "中文报告"
    check_pdf(path, ["中文报告"])


def test_slides():
    from pptx import Presentation

    deck = Presentation()
    titles = ["季度汇总", "销售趋势"]
    for title in titles:
        slide = deck.slides.add_slide(deck.slide_layouts[0])
        slide.shapes.title.text = title
    path = Path("slides.pptx")
    deck.save(path)
    assert [s.shapes.title.text for s in Presentation(path).slides] == titles
    check_pdf(path, titles)


def test_analysis_chart():
    import duckdb
    import matplotlib.pyplot as plt
    import pandas as pd

    frame = pd.DataFrame({"amount": [10, 15]})
    with duckdb.connect() as db:
        db.register("sales", frame)
        assert (
            db.execute("select sum(amount) from sales").fetchone()[0]
            == frame.amount.sum()
            == 25
        )
    frame.plot.bar(legend=False)
    plt.title("金额", fontfamily="Noto Sans CJK JP")
    plt.savefig("analysis.png")
    with Image.open("analysis.png") as chart:
        assert chart.convert("L").getextrema()[0] < 100


def test_browser_research():
    from playwright.sync_api import sync_playwright

    url = "https://fixture.invalid/report"
    denied = "https://denied.invalid/"
    blocked = []

    def route(request):
        if request.request.url == url:
            request.fulfill(
                content_type="text/html",
                body="<h1></h1><script>document.querySelector('h1').textContent=10+15</script>",
            )
        else:
            blocked.append(request.request.url)
            request.abort()

    with sync_playwright() as api:
        browser = api.chromium.launch()
        page = browser.new_page(service_workers="block")
        page.route("**/*", route)
        page.goto(url)
        assert page.locator("h1").inner_text() == "25"
        png = page.screenshot(path="report.png")
        source = {"url": page.url, "sha256": hashlib.sha256(png).hexdigest()}
        Path("source.json").write_text(json.dumps(source))
        assert (
            source["url"] == url
            and Image.open("report.png").convert("L").getextrema()[0] < 100
        )
        # A client-side redirect issues a second navigation through the route.
        with page.expect_event(
            "requestfailed", predicate=lambda r: r.url == denied, timeout=5000
        ):
            page.evaluate("url => { window.location.href = url }", denied)
        assert denied in blocked
        browser.close()


def test_ocr_extract():
    run(
        "convert",
        "-size",
        "640x120",
        "xc:white",
        "-font",
        "Liberation-Sans",
        "-pointsize",
        "60",
        "-gravity",
        "center",
        "-annotate",
        "0",
        "TOTAL 25",
        "text.png",
    )
    assert (
        run("tesseract", "text.png", "stdout", "-l", "eng", "--psm", "7") == "TOTAL 25"
    )


def test_media_convert():
    clip = Path("draft.mp4")
    args = [
        "ffmpeg",
        "-v",
        "error",
        "-f",
        "lavfi",
        "-i",
        "testsrc2=size=160x120:rate=10",
        "-t",
        "1",
        "-c:v",
        "mpeg4",
    ]
    run(*args, clip)
    run("ffmpeg", "-v", "error", "-i", clip, "-c:v", "libvpx-vp9", "result.webm")
    assert (
        run(
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "stream=codec_name",
            "-of",
            "csv=p=0",
            "result.webm",
        )
        == "vp9"
    )
    run("ffmpeg", "-v", "error", "-xerror", "-i", "result.webm", "-f", "null", "-")


def test_cancel_media():
    from tempfile import TemporaryDirectory

    final = Path("/workspace/output/canceled.mp4")
    with TemporaryDirectory(dir="/workspace/tmp") as work:
        draft = Path(work) / "draft.mp4"
        with pytest.raises(subprocess.TimeoutExpired):
            subprocess.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-re",
                    "-f",
                    "lavfi",
                    "-i",
                    "testsrc2=size=160x120:rate=10",
                    "-t",
                    "30",
                    "-c:v",
                    "mpeg4",
                    draft,
                ],
                check=True,
                timeout=1,
            )
            draft.replace(final)
        assert draft.exists()
    assert not draft.exists() and not final.exists()
