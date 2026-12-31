"""Turn defects.onnx into the small layer list that static/cell/vision.js runs."""
import base64
import json

import cv2
import numpy as np

from .pipeline import MODEL


def model():
    import onnx
    from onnx import numpy_helper
    graph = onnx.load(str(MODEL/'defects.onnx')).graph
    init = {t.name: numpy_helper.to_array(t).astype(np.float32) for t in graph.initializer}
    layers, blob, offset = [], [], 0
    def store(a):
        nonlocal offset
        blob.append(np.ascontiguousarray(a).ravel())
        offset += a.size
        return offset-a.size
    for node in graph.node:
        attr = {a.name: onnx.helper.get_attribute_value(a) for a in node.attribute}
        if node.op_type == 'Conv':
            w, b = init[node.input[1]], init[node.input[2]]
            k = w.shape[2]
            if attr['pads'] != [k//2]*4 or attr.get('group', 1) != 1:
                raise ValueError('Unsupported convolution')
            layers.append(dict(op='conv', out=w.shape[0], k=k, stride=attr['strides'][0], weight=store(w), bias=store(b)))
        elif node.op_type == 'Relu':
            layers.append(dict(op='relu'))
        elif node.op_type == 'MaxPool':
            layers.append(dict(op='pool'))
        elif node.op_type == 'Gemm':
            w = init[node.input[1]]
            layers.append(dict(op='head', out=w.shape[0], weight=store(w if attr.get('transB') else w.T), bias=store(init[node.input[2]])))
        elif node.op_type not in ('ReduceMax', 'ReduceMean', 'Concat', 'Softmax', 'Constant'):
            raise ValueError('Operator missing in vision.js: '+node.op_type)
    return dict(layers=layers, weights=base64.b64encode(np.concatenate(blob).astype('<f4').tobytes()).decode(),
                layout=json.loads((MODEL/'layout.json').read_text()), thresholds=json.loads((MODEL/'thresholds.json').read_text()))


def golden():
    return base64.b64encode(cv2.imread(str(MODEL/'golden.png'))[:, :, ::-1].tobytes()).decode()
