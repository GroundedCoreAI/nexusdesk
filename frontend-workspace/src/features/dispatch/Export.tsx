import { useState } from 'react';
import { saveText } from './Delivery';
import c from './zh-CN.json';

async function documentFile(text:string, format:string) {
  if (format === 'pptx') return (await import('./presentation')).presentation(text);
  if (format === 'docx') {
    const {Document,Paragraph,Packer} = await import('docx');
    const doc = new Document({sections:[{children:text.split('\n').map(line=>new Paragraph(line))}]});
    return Packer.toBlob(doc);
  }
  const {default:Excel} = await import('exceljs');
  const book = new Excel.Workbook();
  const sheet = book.addWorksheet(c.sheet);
  for (const line of text.split('\n')) {
    const row = line.trim().replace(/^\||\|$/g,'').split(/\||\t/).map(cell=>cell.trim());
    if (!row.every(cell=>/^:?-{3,}:?$/.test(cell))) sheet.addRow(row);
  }
  sheet.columns.forEach(column=>{column.width=28; column.alignment={wrapText:true};});
  return new Blob([await book.xlsx.writeBuffer()]);
}

export function Export({text}:{text:string}) {
  const [error,setError] = useState(false);
  async function download(format:string) {
    setError(false);
    try {
      const url = URL.createObjectURL(await documentFile(text,format));
      const link = document.createElement('a');
      link.href=url;
      link.download=c.sheet+'.'+format;
      link.click();
      setTimeout(()=>URL.revokeObjectURL(url),30000);
    } catch { setError(true); }
  }
  function print() {
    const popup = window.open('','_blank');
    if (!popup) return setError(true);
    popup.opener=null;
    popup.document.title=c.sheet;
    popup.document.body.style.cssText='white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.65';
    popup.document.body.textContent=text;
    popup.print();
  }
  return <details className="exports"><summary>{c.exports}</summary>
    <div className="actions">
      <button onClick={()=>saveText(c.sheet+'.md',text)}>MD</button>
      {['docx','xlsx','pptx'].map(f=><button key={f} onClick={()=>void download(f)}>{f.toUpperCase()}</button>)}
      <button onClick={print}>{c.print}</button>
    </div>{error && <p role="alert">{c.exportError}</p>}
  </details>;
}
