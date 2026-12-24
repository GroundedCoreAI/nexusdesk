import {randomUUID} from 'node:crypto';
import type {Route} from '@playwright/test';

// The service parses office files. Only image OCR still happens in the browser.
export function mockFiles() {
  const files=new Map<string,{name:string,bytes:Buffer,content:string}>();
  return (route:Route)=>{
    const request=route.request();
    const {pathname,searchParams}=new URL(request.url());
    const [,id,action]=pathname.split('/attachments')[1].split('/');
    const key=id||randomUUID();
    if(!id) {
      // The library lists attachments on mount; only uploads carry a binary body.
      if(request.method()==='GET') return route.fulfill({json:{items:[],has_more:false}});
      const name=searchParams.get('name')!;
      const raw=request.postDataBuffer()!;
      const offset=Number(searchParams.get('ocr_bytes'));
      const bytes=raw.subarray(offset);
      const content=offset?raw.subarray(0,offset).toString():name.endsWith('.pdf')?'HELLO 123':
        /\.(docx|xlsx)$/i.test(name)?'服务':bytes.toString();
      files.set(key,{name,bytes,content});
    }
    const item=files.get(key);
    if(!item) return route.fulfill({status:404});
    if(action==='preview') return route.fulfill({json:{chunks:[{content:item.content}],next_chunk:null}});
    if(action==='download') return route.fulfill({contentType:'application/octet-stream',body:item.bytes});
    return route.fulfill({json:{id:key,name:item.name,size_bytes:item.bytes.length,chars:item.content.length,status:'ready'}});
  };
}
