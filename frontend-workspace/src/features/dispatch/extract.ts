import { unzipSync, strFromU8 } from 'fflate';

async function office(file: File, word: boolean) {
  let total = 0;
  const files = unzipSync(new Uint8Array(await file.arrayBuffer()), {
    filter(entry) {
      const needed = word ? entry.name === 'word/document.xml' :
        /^xl\/(sharedStrings|worksheets\/sheet\d+)\.xml$/.test(entry.name);
      if (needed && (total += entry.originalSize) > 12_000_000) throw Error();
      return needed;
    },
  });
  function xml(path:string) {
    const doc = new DOMParser().parseFromString(strFromU8(files[path]),'application/xml');
    if (doc.querySelector('parsererror') || doc.doctype) throw Error();
    return doc;
  }
  function nodes(parent:Document | Element, tag:string) {
    return Array.from(parent.getElementsByTagNameNS('*',tag));
  }
  const text = (node:Element) => nodes(node,'t').map(t=>t.textContent).join('');
  if (word) return nodes(xml('word/document.xml'),'p').map(text).join('\n');
  const shared = 'xl/sharedStrings.xml' in files ? nodes(xml('xl/sharedStrings.xml'),'si').map(text) : [];
  return Object.keys(files).filter(k=>k.startsWith('xl/worksheets/')).sort().map(path =>
    nodes(xml(path),'row').map(row => nodes(row,'c').map(cell => {
      const v = nodes(cell,'v')[0]?.textContent ?? '';
      const type = cell.getAttribute('t');
      const value = type === 's' ? shared[Number(v)] : type === 'inlineStr' ? text(cell) : v;
      return (cell.getAttribute('r') || '') + '=' + value;
    }).join('\t')).join('\n')).join('\n\n');
}

async function pdf(file:File) {
  const lib = await import('pdfjs-dist');
  lib.GlobalWorkerOptions.workerSrc = (await import('pdfjs-dist/build/pdf.worker.min.mjs?url')).default;
  const task = lib.getDocument({data:await file.arrayBuffer()});
  try {
    const doc = await task.promise;
    let output = '';
    for (let i=1; i<=doc.numPages; i++) {
      const page = await doc.getPage(i);
      const content = await page.getTextContent();
      output += content.items.map(item => 'str' in item ? item.str + (item.hasEOL ? '\n' : ' ') : '').join('') + '\n';
      if (output.length > 16000) throw Error();
    }
    return output.trim();
  } finally { await task.destroy(); }
}

async function ocr(file:File) {
  const {createWorker,OEM} = await import('tesseract.js');
  const workerPath = (await import('tesseract.js/dist/worker.min.js?url')).default;
  const corePath = (await import('tesseract.js-core/tesseract-core-lstm.wasm.js?url')).default;
  const worker = await createWorker('chi_sim+eng',OEM.LSTM_ONLY,{
    workerPath,corePath,langPath:import.meta.env.BASE_URL+'ocr',
  });
  try { return (await worker.recognize(file)).data.text; }
  finally { await worker.terminate(); }
}

export async function extract(file:File, chat=false) {
  if (file.size > (/\.(png|jpe?g)$/i.test(file.name) ? 20*1024**2 : 8_000_000)) throw Error();
  if (/\.pdf$/i.test(file.name)) return pdf(file);
  if (/\.(png|jpe?g)$/i.test(file.name)) return ocr(file);
  if (/\.(docx|xlsx)$/i.test(file.name)) return office(file,/\.docx$/i.test(file.name));
  if (file.size > (chat ? 400000 : 32000)) throw Error();
  return new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(await file.arrayBuffer());
}
