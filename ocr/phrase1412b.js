// Explicit word sequence retrieval only, no truth inference.
function findSpans(corpus, questions) {
 const normalize=s=>s.toLocaleLowerCase("tr").replace(/[âîû]/g,x=>({â:'a',î:'i',û:'u'}[x])).match(/[a-zçğıöşü0-9]+/g)||[]
 const index=new Map(), docs={}
 for(let [num,raw]of Object.entries(corpus)){
   let current=null,last=0
   for(let line of raw){
     if(num==='2709' && last===177 && /geçici madde/i.test(line))break
     const m=line.trim().match(/^\**madde\s+(\d+)\s*[-–—*]/i)
     if(m){
       if(+m[1]<=last){current=null;continue}
       last=+m[1]; current=num+'/'+last; docs[current]=[]
     }
     if(/^\**(?:geçici|ek) madde/i.test(line.trim())) current=null
     if(current && line.trim() && !/^(#|\||【|---|<|\*\*[^*]+\*\*$)/.test(line.trim()) && (m || /[.;:]([⁰¹²³⁴⁵⁶⁷⁸⁹]*)$/.test(line.trim())))docs[current].push('|',...normalize(line))
   }
 }
 for(let [id,terms]of Object.entries(docs)){
    for(let i=0;i<=terms.length-6;i++){
      let k=terms.slice(i,i+6).join(' ')
      if(!index.has(k))index.set(k,[])
      index.get(k).push([id,i])
    }
 }
 const hits=[]
 for(let [id,_,stem,opts]of questions){
   for(let [j,text] of [stem,...opts].entries()){
     const t=normalize(text);let best=0, matches=[]
     for(let i=0;i<=t.length-6;i++){
       for(let [ref,start]of index.get(t.slice(i,i+6).join(' '))||[]){
         let n=6
         while(i+n<t.length && docs[ref][start+n]===t[i+n])n++
         if(n>best){best=n;matches=[]}
         if(n===best)matches.push([ref,i,n,t.length])
       }
     }
     if(matches.length && new Set(matches.map(m=>m[0])).size===1)hits.push([id,j,...matches[0]])
   }
 }
 return hits
}
if(typeof module!=='undefined') module.exports=findSpans;