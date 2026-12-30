"""Fixed guest transformations. Data and generated source are never evaluated."""

import hashlib
import json
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from agent_platform.business_capabilities.attachments import projects, service
from agent_platform.core_platform.authorization.bindings import restore_binding
from agent_platform.core_platform.platform_services.i18n import customer_language
from agent_platform.core_platform.platform_services.persistence.store import DomainError, one
from agent_platform.core_platform.platform_services.platform_messages import platform_text


class Inspect(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Workbook(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    chart: bool = False
    column: int | None = Field(default=None, ge=1, le=100)


class SourceName(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    name: str = Field(min_length=1, max_length=400)


class Source(SourceName):
    content: str = Field(min_length=1, max_length=24000)


def descriptor(name, description, schema):
    return {
        "type": "function",
        "name": name,
        "description": description,
        "inputSchema": schema.model_json_schema(),
        "deferLoading": False,
    }


# Keep the renderer inside the sandbox. No shell, external links or CSV formulas.
RENDER = r"""
import csv,io,json,math,os,re,sys,zipfile
from openpyxl import Workbook,load_workbook
from openpyxl.chart import BarChart,Reference
from openpyxl.utils import get_column_letter
src,chart,column,total_label=sys.argv[1:]
if src.endswith('.csv'):
    w=Workbook()
    sheet=w.active
    with open(src,encoding='utf-8-sig',newline='') as f:
        for n,row in enumerate(csv.reader(f)):
            if n>10000 or not 1<=len(row)<=100: raise ValueError()
            for j,v in enumerate(row,1):
                cell=sheet.cell(n+1,j)
                if n and re.fullmatch(r'-?[0-9]{1,14}(?:\.[0-9]{1,10})?',v.strip()):
                    cell.value=float(v)
                else:
                    cell.value=v
                    cell.data_type='s'
    end=sheet.max_row
    if end<2: raise ValueError()
    choices=[j for j in range(1,sheet.max_column+1)
             if all(type(sheet.cell(i,j).value) in (int,float) for i in range(2,end+1))]
    col=int(column) or choices[-1]
    if col not in choices:raise ValueError()
    letter=get_column_letter(col)
    if col!=1: sheet.cell(end+1,1,total_label)
    sheet.cell(end+1,col,f'=SUM({letter}2:{letter}{end})')
    sheet.freeze_panes='A2'
else:
    w=load_workbook(src,keep_links=False)
    sheet=w.active
    end=sheet.max_row-1
    col=next(c.column for c in sheet[end+1] if c.data_type=='f')
    letter=get_column_letter(col)
    if sheet.cell(end+1,col).value!=f'=SUM({letter}2:{letter}{end})':raise ValueError()
total=math.fsum(sheet.cell(i,col).value for i in range(2,end+1))
if chart=='1':
    graph=BarChart()
    graph.title=str(sheet.cell(1,col).value)
    graph.add_data(Reference(sheet,min_col=col,min_row=1,max_row=end),titles_from_data=True)
    if col!=1: graph.set_categories(Reference(sheet,min_col=1,min_row=2,max_row=end))
    sheet.add_chart(graph,get_column_letter(sheet.max_column+2)+'2')
buf=io.BytesIO()
w.save(buf)
with zipfile.ZipFile(buf) as z,zipfile.ZipFile('/workspace/output/report.xlsx','x',zipfile.ZIP_DEFLATED) as result:
    for item in z.namelist():
        raw=z.read(item)
        if item=='xl/worksheets/sheet1.xml':
            if raw.count(b'</f><v></v>')!=1:raise ValueError()
            raw=raw.replace(b'</f><v></v>',f'</f><v>{total}</v>'.encode())
        result.writestr(item,raw)
print(json.dumps(dict(total=total,rows=end-1,chart=chart=='1')))
"""


def source_output(path: str) -> str:
    parts = path.split("/")
    if not projects.allowed(path) or len(parts) > 12 or any(len(part) > 150 for part in parts):
        raise DomainError("invalid_project_manifest", 422)
    name = parts[-1]
    service.limits(name)
    # Publication scans only flat files. Keep logical paths in the snapshot.
    return name if len(parts) == 1 else hashlib.sha256(path.encode()).hexdigest()[:16] + "-" + name


class Exports:
    def __init__(self, files):
        self.files = files
        self.paths = {}
        self.parents = {}
        self.snapshot = None
        self.source = None
        self.tools = [
            descriptor(
                "inspect_project_directory",
                "Ask the user to approve a one-time pwd in the project directory. Takes no arguments.",
                Inspect,
            )
        ]
        self.restored = {}

    async def prepare(self, budget):
        f = self.files
        binding = restore_binding(f.runtime)
        ids = f.runtime["config"].get("attachment_ids") or []
        async with f.engine.begin() as conn:
            await f.check(conn)
            # Conversation uploads accumulate. A single selected published workbook
            # takes precedence over its original CSV. Never guess between reports.
            reports = []
            for index, aid in enumerate(ids, 1):
                item = await service.owned(conn, binding, UUID(aid))
                ext = service.limits(item["name"])[0]
                if ext == "csv" and len(ids) == 1:
                    self.source = "/workspace/input/input-01.csv"
                elif item["name"] == "report.xlsx" and (item["outline"] or {}).get("artifact"):
                    reports.append((index, UUID(aid)))
            if len(reports) == 1:
                index, parent = reports[0]
                self.source = f"/workspace/input/input-{index:02d}.xlsx"
                self.parents["report.xlsx"] = parent
            previous = await one(
                conn,
                """
                SELECT s.id,s.version,s.digest FROM codex_project_snapshots s
                JOIN codex_sandbox_runs r USING(correlation_id)
                JOIN runtime_runs u ON u.id=r.run_id
                WHERE u.conversation_id=:conv AND r.actor=:principal AND r.tenant_id=:tenant
                AND r.business_id=:business AND r.workspace_id=:workspace
                AND u.status='completed' AND r.status='succeeded'
                ORDER BY u.created_at DESC LIMIT 1""",
                conv=binding.conversation_id,
                **service.owner(binding),
            )
        if self.source:
            self.tools.append(
                descriptor(
                    "export_workbook",
                    "Convert the attached CSV to report.xlsx with a SUM formula, or add a chart to the attached report.xlsx. column is a one-based numeric column, omit for last numeric column.",
                    Workbook,
                )
            )
        if not ids:
            if previous:
                self.snapshot = previous["id"]
                self.restored = await f.restore_project(
                    previous["id"], previous["version"], previous["digest"], budget
                )
                self.tools.append(
                    descriptor(
                        "read_source",
                        "Read a restored private UTF-8 source file. Available names: "
                        + ", ".join(sorted(self.restored)),
                        SourceName,
                    )
                )
            self.tools.append(
                descriptor(
                    "save_source",
                    "Stage one UTF-8 source file for the private project snapshot. Use relative paths (e.g. src/main.py), at most 10 files, and complete text. Never include secrets.",
                    Source,
                )
            )

    async def stage(self, name, args):
        f = self.files
        async with f.engine.begin() as conn:
            await f.check(conn)
        if name == "inspect_project_directory":
            from opensandbox.models.execd import RunCommandOpts

            Inspect.model_validate(args)
            result = await f.box.commands.run(
                ["/bin/pwd"], opts=RunCommandOpts(working_directory="/workspace/project")
            )
            if (
                result.error
                or result.exit_code != 0
                or "".join(x.text for x in result.logs.stdout).strip() != "/workspace/project"
            ):
                raise DomainError("inspection_failed", 422)
            return "/workspace/project"
        if name == "export_workbook" and self.source:
            spec = Workbook.model_validate(args)
            result = await f.box.commands.run(
                [
                    "/opt/venv/bin/python3",
                    "-I",
                    "-c",
                    RENDER,
                    self.source,
                    str(int(spec.chart)),
                    str(spec.column or 0),
                    platform_text.text(
                        "sandbox_workbook_total",
                        customer_language(None, f.runtime.get("input") or ""),
                    ),
                ]
            )
            if result.error or result.exit_code != 0:
                raise DomainError("workbook_failed", 422)
            stats = json.loads("".join(x.text for x in result.logs.stdout))
            return json.dumps({"staged": "report.xlsx", "stats": stats})
        if name == "read_source" and self.snapshot:
            path = SourceName.model_validate(args).name
            if path not in self.restored or len(self.restored[path]) > 96000:
                raise DomainError("artifact_denied", 403)
            return self.restored[path].decode()
        if name == "save_source" and not f.runtime["config"].get("attachment_ids"):
            src = Source.model_validate(args)
            output = source_output(src.name)
            names = set(self.restored) | set(self.paths.values()) | {src.name}
            if (
                len(names) > 10
                or self.paths.get(output, src.name) != src.name
                or any(child.startswith(parent + "/") for child in names for parent in names)
            ):
                raise DomainError("invalid_project_manifest", 422)
            await f.box.files.write_file(
                "/workspace/output/" + output, src.content.encode(), mode=600
            )
            self.paths[output] = src.name
            return "Staged " + src.name
        raise DomainError("artifact_denied", 403)
