// Local RapidAI conversion of PaddleOCR latin PP-OCRv5. One line per request.
const fs=require('fs'), path=require('path'), readline=require('readline'),crypto=require('crypto')
const home=path.resolve(process.env.OCR12_HOME||'deps12')
const ort=require(path.join(home,'node_modules/onnxruntime-node'))
async function main(){
 const bytes=fs.readFileSync(path.join(home,'latin.onnx'))
 if(crypto.createHash('sha256').update(bytes).digest('hex')!=='b20bd37c168a570f583afbc8cd7925603890efbcdc000a59e22c269d160b5f5a')throw Error('Unexpected model')
 const chars=['',...bytes.subarray(bytes.lastIndexOf('character')+12).toString('utf8').trimEnd().split('\n'),' ']
 const m=await ort.InferenceSession.create(bytes,{intraOpNumThreads:1,interOpNumThreads:1})
 for await (const line of readline.createInterface({input:process.stdin})){
  const b=Buffer.from(line,'base64'),w=b.length/48,x=new Float32Array(b.length*3)
  for(let i=0;i<b.length;i++)x[i]=x[i+b.length]=x[i+2*b.length]=b[i]/127.5-1
  let y=(await m.run({x:new ort.Tensor('float32',x,[1,3,48,w])}))[m.outputNames[0]]
  const n=y.dims[2],a=y.data
  if(n!==chars.length)throw Error(n+' / '+chars.length)
  let last=-1,s='',p=0,count=0
  for(let i=0;i<a.length;i+=n){let best=0;for(let j=1;j<n;j++)if(a[i+j]>a[i+best])best=j
   if(best&&last!==best){s+=chars[best];p+=a[i+best];count++}last=best}
  console.log(JSON.stringify([s,p/Math.max(count,1)]))
 }
}
main().catch(e=>{console.error(e);process.exitCode=1})