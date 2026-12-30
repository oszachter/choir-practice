# Stores the large weights as 16-bit floats and widens them again when the model loads: half the download, same 32-bit arithmetic
import onnx,numpy as np,glob,os,sys
from onnx import numpy_helper as h,helper,TensorProto as T
H=os.path.expanduser('~/omr/v/lib/python3.13/site-packages/homr/')
for f in glob.glob(H+'*/*.onnx'):
    m=onnx.load(f); g=m.graph; new=[]; keep=[]; worst=0
    for t in g.initializer:
        if t.data_type==T.FLOAT and np.prod(t.dims)>256:
            a=h.to_array(t); b=a.astype(np.float16)
            if not np.isfinite(b).all(): keep.append(t); print('kept',t.name); continue
            n=h.from_array(b,t.name+'__16'); keep.append(n); new.append(helper.make_node('Cast',[t.name+'__16'],[t.name],to=T.FLOAT))
        else: keep.append(t)
    del g.initializer[:]; g.initializer.extend(keep)
    nodes=new+list(g.node); del g.node[:]; g.node.extend(nodes)
    names={t.name for t in keep}; ins=[i for i in g.input if i.name not in {n.output[0] for n in new}]; del g.input[:]; g.input.extend(ins)
    o=os.path.expanduser('~/web/models/')+os.path.basename(f); onnx.save(m,o); print(os.path.basename(f)[:30],os.path.getsize(f)>>20,os.path.getsize(o)>>20,'MB',len(new),'weights; dtypes left',{x.data_type for x in keep},'ops',len(g.node))
