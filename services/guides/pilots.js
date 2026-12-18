'use strict';
// File bytes, metadata, recognised text and budget values never enter event labels.
if (byId('fare')) {
  const update = () => {
    const cents = id => Math.round(number(id)*100);
    const total = cents('fare')*number('tickets') + cents('fees');
    const left = cents('balance') - total;
    byId('fareResult').textContent = valid('balance','fare','tickets','fees') ?
      'Total $'+(total/100).toFixed(2)+' · $'+(Math.abs(left)/100).toFixed(2)+(left<0?' short':' remaining') :
      'Use positive whole ticket counts and dollar amounts with up to two decimals.';
  };
  document.querySelector('.tool').oninput=update;
  byId('two').onclick=()=>{ byId('tickets').value=2;update(); };
  update();
}

if (byId('localFile')) {
  const input=byId('localFile'), status=byId('fileStatus'), preview=byId('preview');
  let generation=0, worker=null, facts=null;
  const engine='/services/engine/';
  function showFacts() {
    if(!facts) return;
    const {size,pages,info}=facts;
    const result=byId('facts');
    result.hidden=false;
    const fits=pages<=number('maxPages') && size<=number('maxMB')*1000000;
    result.textContent=[
      pages+' page(s) · '+size.toLocaleString('en-US')+' bytes',
      valid('maxPages','maxMB') ? (fits?'Within both limits':'Exceeds your '+[pages>number('maxPages')?'page':'',size>number('maxMB')*1000000?'size':''].filter(Boolean).join(' and ')+' limit') : 'Check both limits.',
      'PDF '+(info.PDFFormatVersion||'—')+' · '+(info.EncryptFilterName?'Encrypted':'No encryption reported'),
      'Title · '+(info.Title||'—'),'Author · '+(info.Author||'—'),'Created with · '+(info.Creator||'—')
    ].join('\n');
  }
  function clear(){
    generation++;
    if(worker) worker.terminate();
    worker=null;
    status.textContent='';
    if(preview) {
      preview.width=0; preview.hidden=true;
      byId('recognised').value=''; byId('copyText').disabled=true;
    } else {
      byId('facts').hidden=true; byId('facts').textContent=''; facts=null;
    }
  }
  function paint(w,h) {
    preview.width=w;preview.height=h;
    const ctx=preview.getContext('2d',{willReadFrequently:true});
    ctx.fillStyle='white';ctx.fillRect(0,0,w,h);
    return ctx;
  }
  async function recognise(id){
    status.textContent='Starting local OCR…';
    if (!window.Tesseract) {
      await new Promise((resolve,reject)=>{
        const script=document.createElement('script');
        script.onload=resolve;script.onerror=reject;script.src=engine+'tesseract.min.js';
        document.head.append(script);
      });
    }
    if(id!==generation)return;
    const reader=await Tesseract.createWorker('eng',1,{
      workerPath:location.origin+engine+'worker.min.js', workerBlobURL:false,
      langPath:location.origin+engine.slice(0,-1),corePath:location.origin+engine+'tesseract-core-lstm.wasm.js',
      cacheMethod:'none',
      logger:m=>{
        if(id!==generation)return;
        if(m.status==='loading tesseract core') status.textContent='1 / 3 · Loading OCR engine (4 MB)…';
        else if(m.status==='loading language traineddata') status.textContent='2 / 3 · Loading English data (3 MB)…';
        else if(m.status==='recognizing text') status.textContent='3 / 3 · OCR · '+Math.round(m.progress*100)+'%';
      }
    });
    if(id!==generation){reader.terminate();return}
    worker=reader;
    try {
      const {data}=await reader.recognize(preview);
      if(id!==generation)return;
      byId('recognised').value=data.text.trim();
      byId('copyText').disabled=!data.text.trim();
      status.textContent=data.text.trim()?'Review the text before copying.':'No text found. Try a sharper photo.';
      if(data.text.trim())count('ocr-local');
    } finally { if(worker===reader){worker=null;reader.terminate()} }
  }
  async function run(file,demo=false){
    clear();
    const id=generation;
    let task;
    try {
      if(demo && preview) {
        const ctx=paint(1200,460);
        ctx.font='bold 54px Arial';ctx.fillStyle='#141414';
        ['SAMPLE RECEIPT','Reference MM-2046','Train ticket     24.50 USD','Total            24.50 USD'].forEach((line,i)=>ctx.fillText(line,75,90+i*96));
      }else {
        if(demo){
          const res=await fetch('/services/sample.pdf',{credentials:'omit'});
          if(!res.ok)throw Error();
          file=await res.blob();
        }
        if(!file || !file.size || file.size>(preview?12:25)*1000000) throw Error();
        status.textContent='Reading locally…';
        if(preview && ['image/jpeg','image/png'].includes(file.type)){
          const img=await createImageBitmap(file);
          if(id!==generation){img.close();return}
          const scale=Math.min(1,2400/Math.max(img.width,img.height));
          const ctx=paint(Math.ceil(img.width*scale),Math.ceil(img.height*scale));
          ctx.drawImage(img,0,0,preview.width,preview.height); img.close();
        }else{
          const pdf=await import(engine+'pdf.min.mjs');
          pdf.GlobalWorkerOptions.workerSrc=engine+'pdf.worker.min.mjs';
          task=pdf.getDocument({data:new Uint8Array(await file.arrayBuffer()),isEvalSupported:false,
            enableXfa:false,maxImageSize:25000000,stopAtErrors:true,useWorkerFetch:false});
          const doc=await task.promise;
          if(id!==generation)return;
          if(!preview) {
            const {info}=await doc.getMetadata();
            if(id!==generation)return;
            facts={size:file.size,pages:doc.numPages,info};
            showFacts();status.textContent='Checked on this device.';
            count('pdf-local');return;
          }
          if(doc.numPages!==1){status.textContent='Choose a one-page PDF for OCR.';return}
          const first=await doc.getPage(1), original=first.getViewport({scale:1});
          if(id!==generation)return;
          const viewport=first.getViewport({scale:2400/Math.max(original.width,original.height)});
          const canvas=document.createElement('canvas');
          canvas.width=Math.ceil(viewport.width);canvas.height=Math.ceil(viewport.height);
          await first.render({canvasContext:canvas.getContext('2d'),viewport}).promise;
          if(id!==generation)return;
          paint(canvas.width,canvas.height).drawImage(canvas,0,0);
        }
      }
      if(id!==generation)return;
      preview.hidden=false;
      await recognise(id);
    } catch (e) {
      if(id===generation)status.textContent=e.name==='PasswordException'?'Password-protected PDF. Choose an unlocked copy.':'Could not process this file. Check its format and size, or try the sample.';
    } finally {if(task)await task.destroy()}
  }
  input.onchange=()=>{if(input.files[0])run(input.files[0]);else clear()};
  byId('tryLocal').onclick=()=>{input.value='';run(null,true)};
  byId('resetFile').onclick=()=>{input.value='';clear()};
  if(preview)byId('copyText').onclick=async()=>{
    try{await navigator.clipboard.writeText(byId('recognised').value);status.textContent='Copied.';count('copy')}
    catch{status.textContent='Select the text and copy manually.'}
  };
  else byId('maxPages').oninput=byId('maxMB').oninput=showFacts;
}
