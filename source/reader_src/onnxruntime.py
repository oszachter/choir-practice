# The small part of the onnxruntime interface that homr uses, on top of the browser build (see worker.js)
import js
import numpy as np

TYPES = {1: np.float32, 2: np.uint8, 3: np.int8, 6: np.int32, 7: np.int64, 9: np.bool_, 11: np.float64}
CODES = {np.dtype(v): k for k, v in TYPES.items()}


class OrtValue:
    def __init__(self, handle):
        self.handle = handle

    @staticmethod
    def ortvalue_from_numpy(a, *_):
        a = np.ascontiguousarray(a)
        return OrtValue(js.ortTensor(CODES[a.dtype], a.reshape(-1).view(np.uint8) if a.size else np.zeros(0, np.uint8), js.JSON.parse(str(list(a.shape)))))

    def numpy(self):
        code, dims, data = js.ortRead(self.handle)
        return np.frombuffer(data.to_py(), TYPES[code]).reshape(dims.to_py())

    def __del__(self):
        js.ortRelease(self.handle)


class IOBinding:
    def __init__(self):
        self.inputs, self.names, self.outputs = {}, [], []

    def bind_cpu_input(self, name, a):
        self.inputs[name] = OrtValue.ortvalue_from_numpy(a)

    def bind_ortvalue_input(self, name, v):
        self.inputs[name] = v

    def bind_output(self, name, *_):
        if name not in self.names:
            self.names.append(name)

    def get_outputs(self):
        return self.outputs


class InferenceSession:
    def __init__(self, path, *_, **__):
        self.id, names = js.ortSession(str(path).split('/')[-1])
        self.outputs = list(names)
        self.pictures, self.blank = str(path).split('/')[-1].startswith('segnet'), None

    def io_binding(self):
        return IOBinding()

    def _run(self, names, inputs):
        out = js.ortRun(self.id, '\n'.join(inputs), '\n'.join(names), js.JSON.parse(str([v.handle for v in inputs.values()])))
        return [OrtValue(h) for h in out]

    def run(self, names, inputs):
        if self.pictures and len(next(iter(inputs.values()))) > 1:  # one piece of the page at a time needs far less memory
            (name, batch), = inputs.items()
            out = []
            for i in range(len(batch)):
                white = bool((batch[i] == batch[i].flat[0]).all())
                r = self.blank if white and self.blank is not None else self.run(names, {name: batch[i:i + 1]})
                if white:
                    self.blank = r
                out.append(r)
            return [np.concatenate(x) for x in zip(*out)]
        return [v.numpy() for v in self._run(names or self.outputs, {k: OrtValue.ortvalue_from_numpy(v) for k, v in inputs.items()})]

    def run_with_iobinding(self, iobinding):
        iobinding.outputs = self._run(iobinding.names, iobinding.inputs)


def get_available_providers():
    return ['CPUExecutionProvider']
