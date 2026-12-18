"""Local text recognizers. No downloads during processing."""
import base64,os,subprocess,json,re,hashlib,zipfile,io,time
from pathlib import Path
from PIL import Image,ImageOps
import numpy as np
os.environ['OMP_THREAD_LIMIT']='1'
HOME=Path(os.getenv('OCR12_HOME','deps12'))
class Paddle:
 def __init__(self):
    self.proc=subprocess.Popen(['node',str(Path(__file__).with_name('paddle12.cjs'))],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
 def __call__(self,im):
    w=max(8,round(im.width*48/im.height))
    im=im.convert('L').resize((w,48),Image.Resampling.LANCZOS)
    im=ImageOps.expand(im,(4,0,4,0),fill=255)
    self.proc.stdin.write(base64.b64encode(im.tobytes())+b'\n');self.proc.stdin.flush()
    return json.loads(self.proc.stdout.readline())
 def close(self):
    self.proc.stdin.close();self.proc.wait(timeout=10)
class BelgeX:
 def __init__(self):
    import tesserocr
    self.api=tesserocr.PyTessBaseAPI(path='fast',lang='tur',psm=7,oem=1)
 def __call__(self,im):
    self.api.SetImage(ImageOps.expand(im,8,255))
    return self.api.GetUTF8Text().strip(),self.api.MeanTextConf()/100
 def close(self):self.api.End()

class Easy:
 """EasyOCR Latin generation 2 recognition head, CPU inference on pre-cut lines."""
 def __init__(self):
    import torch as t,ast
    self.t=t;t.set_num_threads(1)
    raw=zipfile.ZipFile(HOME/'easy.zip').read('latin_g2.pth')
    if hashlib.md5(raw).hexdigest()!='469869130aad1a34e8f9086f4262bc59':raise ValueError('EasyOCR weights')
    self.w={k.removeprefix('module.'):v for k,v in t.load(io.BytesIO(raw),map_location='cpu',weights_only=True).items()}
    config=(HOME/'easyconfig.txt').read_text(encoding='utf8').split("'latin_g2':")[1]
    self.chars=['']+list(ast.literal_eval(config.split("'characters':")[1].splitlines()[0].strip().rstrip(',')))
    assert len(self.chars)==self.w['Prediction.weight'].shape[0]
    self.rnns=[]
    for i in range(2):
        layer=t.nn.LSTM(256,256,batch_first=True,bidirectional=True)
        prefix=f'SequenceModeling.{i}.rnn.'
        layer.load_state_dict({k[len(prefix):]:v for k,v in self.w.items() if k.startswith(prefix)})
        self.rnns.append(layer.eval())
 def __call__(self,im):
    t=self.t;f=t.nn.functional;w=self.w
    with t.inference_mode():
        x=im.convert('L').resize((max(16,round(im.width*64/im.height)),64),Image.Resampling.LANCZOS)
        x=t.tensor(np.array(x),dtype=t.float32)[None,None]/127.5-1
        for i in (0,3,6,8,11,14,18):
            a=f'FeatureExtraction.ConvNet.{i}.'
            x=f.conv2d(x,w[a+'weight'],w.get(a+'bias'),padding=int(i!=18))
            if i in (11,14):
                b=f'FeatureExtraction.ConvNet.{i+1}.'
                x=f.batch_norm(x,*[w[b+s] for s in ('running_mean','running_var','weight','bias')])
            x=f.relu(x)
            if i in (0,3,8,14):x=f.max_pool2d(x,2 if i<6 else (2,1))
        x=x.mean(2).transpose(1,2)
        for i,m in enumerate(self.rnns):
            b=f'SequenceModeling.{i}.linear.'
            x=f.linear(m(x)[0],w[b+'weight'],w[b+'bias'])
        a=f.linear(x,w['Prediction.weight'],w['Prediction.bias'])[0].softmax(-1)
        prob,ids=a.max(-1);last=0;txt='';con=[]
        for i,p in zip(ids.tolist(),prob.tolist()):
            if i and i!=last:txt+=self.chars[i];con.append(p)
            last=i
        return txt.strip(),sum(con)/max(len(con),1)
 def close(self):pass
