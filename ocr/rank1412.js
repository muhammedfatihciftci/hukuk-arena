// Corpus: official consolidated texts as arrays of lines, keyed by law number.
// Returns search suggestions only. No legal decision or answer-key input.
function rank(corpus, questions) {
 const terms = s => [...new Set((s.toLocaleLowerCase('tr').match(/[a-zçğıöşü]{4,}/g)||[])
   .filter(w=>! /^(göre|aşağıdaki.*|hangisi.*|sayılı|kanunu.*|anayasa.*|türk|yukarıdaki.*)$/.test(w)).map(w=>w.slice(0,6)))]
 const docs = {}, df={}, inv={}
 for (let [law,lines] of Object.entries(corpus)) {
   let key=null,last=0
   for (let line of lines) {
     const m=line.trim().match(/^\**madde\s+(\d+)\s*[-–—*]/i)
     if (law==='2709' && last===177 && /geçici madde/i.test(line)) break
     if (m) {
       if (+m[1]<=last) {key=null;continue}
       last=+m[1];key=law+'/'+last;docs[key]=''
     }
     if (/^\**(?:geçici|ek) madde/i.test(line.trim())) key=null
     if (key) docs[key]+=' '+line
   }
 }
 for(let [key,s] of Object.entries(docs)){
   const tokens=terms(s)
   for(let w of tokens){df[w]=(df[w]||0)+1;(inv[w]??=[]).push(key)}
   docs[key]=Math.pow(25+tokens.length,.4)
 }
 const n=Object.keys(docs).length
 return questions.map(([i,k,stem,choices])=>[i,...choices.map(opt=>{
    let scores={},hits={}
    const laws={anayasa:['2709'],is:['4857','6098'],ticaret:['6102','6098'],milletlerarasi:['5901','5718']}[k]
    for (let [s,boost] of [[stem,1],[opt,1.8]]) for(let w of terms(s)) for(let key of inv[w]||[]){
       if(!laws.includes(key.split('/')[0]))continue
       scores[key]=(scores[key]||0)+boost*Math.log(n/df[w])/docs[key]
       ;(hits[key]??=new Set()).add(w)
    }
    return Object.keys(scores).filter(a=>hits[a].size>=3).sort((a,b)=>scores[b]-scores[a])[0]||''
 })])
}
if(typeof module!=='undefined') module.exports=rank;