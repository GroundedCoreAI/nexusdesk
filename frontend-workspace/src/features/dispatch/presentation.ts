import PptxGenJS from 'pptxgenjs';
import c from './zh-CN.json';

const clean=(value:string)=>value.replace(/!?(?:\[([^\]]*)\])\([^)]+\)/g,'$1')
  .replace(/\*\*|__|`/g,'').replace(/^[-*•]\s+/,'').trim();

function sections(text:string) {
  const pages:{title:string;lines:string[]}[]=[];
  let heading='';
  let lines:string[]=[];
  function flush(){
    if(!heading&&!lines.length) return;
    pages.push({title:heading||c.sheet,lines});
    heading='';lines=[];
  }
  for(const raw of text.split(/\r?\n/)){
    const line=raw.trim();
    if(!line||line.startsWith('```')) continue;
    if(/^---+$/.test(line)){flush();continue;}
    if(/^#{1,4}\s+/.test(line)){
      flush();heading=clean(line.replace(/^#+\s+/,''));continue;
    }
    const chars=Array.from(clean(line));
    for(let start=0;start<chars.length;start+=76) {
      if(lines.length===5){const title=heading;flush();heading=title;}
      lines.push(chars.slice(start,start+76).join(''));
    }
  }
  flush();
  if(!pages.length) throw Error();
  return pages;
}

export async function presentation(text:string):Promise<Blob> {
  const pages=sections(text);
  const deck=new PptxGenJS();
  deck.layout='LAYOUT_WIDE';
  deck.author='NexusDesk';
  deck.title=pages[0].title;
  const navy='132B47',teal='137E77';
  pages.forEach(({title,lines},index)=>{
    const slide=deck.addSlide();
    const cover=!lines.length;
    slide.background={color:cover?navy:'F7F9FC'};
    const ink=cover?'FFFFFF':navy;
    const accent=cover?'67DDC4':teal;
    const font={fontFace:'Microsoft YaHei',margin:0,fit:'shrink' as const};
    slide.addShape(deck.ShapeType.rect,{x:0,y:0,w:0.14,h:7.5,line:{transparency:100},fill:{color:accent}});
    slide.addText('NexusDesk',{...font,x:0.78,y:0.38,w:6,h:0.3,fontSize:13,bold:true,color:accent});
    slide.addText(title,{...font,x:0.76,y:cover?2.1:0.82,w:11.8,h:cover?2.7:0.86,
      fontSize:cover?38:28,bold:true,color:ink});
    lines.forEach((line,i)=>{
      const y=1.92+i*0.94;
      slide.addText(String(i+1).padStart(2,'0'),{...font,x:0.8,y,w:0.6,h:0.79,fontSize:16,color:accent,bold:true});
      slide.addText(line,{...font,x:1.53,y,w:10.98,h:0.8,fontSize:18,color:ink});
    });
    slide.addText((index+1)+' / '+pages.length,{...font,x:10.45,y:6.86,w:2.1,h:0.31,align:'right',fontSize:12,color:accent});
  });
  const result=await deck.write({outputType:'blob',compression:true});
  if(!(result instanceof Blob)) throw Error();
  return result;
}
