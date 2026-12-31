"""Train the site comparator and choose thresholds. Reads train and validation only."""
import json

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from .dataset import CACHE, SPLITS
from .pipeline import MODEL, normalise

EPOCHS, BATCH, SEED = 24, 256, 19
WEIGHTS = (1., 1., 1.5, 1., 2.)      # ok, missing, shifted, reversed, bridge


class Comparator(nn.Module):
    """Six input channels: normalised site crop and normalised golden crop."""

    def __init__(self):
        super().__init__()
        def block(a, b, k, s=1):
            return [nn.Conv2d(a, b, k, s, k//2, bias=False), nn.BatchNorm2d(b), nn.ReLU()]
        self.features = nn.Sequential(*block(6, 16, 5, 2), *block(16, 32, 3), nn.MaxPool2d(2),
                                      *block(32, 48, 3), nn.MaxPool2d(2), *block(48, 64, 3))
        self.head = nn.Linear(128, 5)

    def forward(self, x):
        x = self.features(x)
        return self.head(torch.cat([x.amax((2, 3)), x.mean((2, 3))], 1))


class Probabilities(nn.Module):
    """Export form. Batch norm is folded into the convolutions so the browser needs few operators."""

    def __init__(self, net):
        super().__init__()
        layers, mods = [], list(net.features)
        for i, m in enumerate(mods):
            if isinstance(m, nn.Conv2d):
                layers.append(torch.nn.utils.fusion.fuse_conv_bn_eval(m, mods[i+1]))
            elif not isinstance(m, nn.BatchNorm2d):
                layers.append(m)
        self.features, self.head = nn.Sequential(*layers), net.head

    def forward(self, x):
        x = self.features(x)
        return torch.softmax(self.head(torch.cat([x.amax((2, 3)), x.mean((2, 3))], 1)), 1)


def tensors(split, device):
    with np.load(CACHE/f'{split}.npz') as z:
        return torch.from_numpy(z['crops']).to(device), torch.from_numpy(z['labels'].astype(np.int64)).to(device), z['index']


def norm(c):
    c = c.float()/255
    return ((c-c.mean((1, 2, 3), keepdim=True))/(c.std((1, 2, 3), keepdim=True, correction=0)+.02)).permute(0, 3, 1, 2)


def choose(risk, bad):
    """Operating budgets on good validation boards. The baseline uses the same two budgets.

    fail: at most 0.2% of good boards are rejected.
    pass: at most 1% of good boards are rejected or sent to review.
    """
    good = np.sort(risk[~bad])[::-1]
    cut = lambda share: float((good[int(share*len(good))-1]+good[int(share*len(good))])/2)
    return {'fail': cut(.002), 'pass': cut(.01)}


def main():
    torch.manual_seed(SEED)
    rng = np.random.default_rng(SEED)
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    import cv2
    from .pipeline import crops, layout, register
    plan = layout()
    golden = cv2.imread(str(MODEL/'golden.png'))[:, :, ::-1]
    ref = torch.from_numpy(normalise(crops(golden, register(golden, plan['fiducials']), plan['sites'])).transpose(0, 3, 1, 2)).float().to(device)
    x, y, _ = tensors('train', device)
    vx, vy, vi = tensors('validation', device)
    n = len(x)*16
    weights = torch.tensor(WEIGHTS, device=device)
    net = Comparator().to(device)
    opt = torch.optim.AdamW(net.parameters(), 3e-3, weight_decay=1e-3)
    steps = EPOCHS*(n//BATCH)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, 6e-3, steps)
    history = []
    def score():
        net.eval()
        with torch.no_grad():
            return torch.cat([torch.softmax(net(torch.cat([norm(b), ref], 1)), 1) for b in vx]).view(-1, 16, 5)
    for epoch in range(EPOCHS):
        net.train()
        order, total = torch.from_numpy(rng.permutation(n)).to(device), 0.
        for k in range(n//BATCH):
            i = order[k*BATCH:(k+1)*BATCH]
            b, s = i//16, i % 16
            loss = F.cross_entropy(net(torch.cat([norm(x[b, s]), ref[s]], 1)), y[b, s], weight=weights, label_smoothing=.01)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
            sched.step()
            total += loss.item()
        p = score()
        history.append(dict(epoch=epoch+1, loss=round(total/(n//BATCH), 4), validation_site_accuracy=round((p.argmax(-1) == vy).float().mean().item(), 5)))
        print(history[-1], flush=True)
    risk = (1-score()[:, :, 0]).amax(1).cpu().numpy()
    bad = (vy > 0).any(1).cpu().numpy()
    thresholds = choose(risk, bad)
    export = Probabilities(net.cpu().eval()).eval()
    torch.onnx.export(export, (torch.zeros(16, 6, 48, 48),), str(MODEL/'defects.onnx'), input_names=['pair'], output_names=['probabilities'],
                      dynamic_axes={'pair': {0: 'sites'}}, opset_version=17, dynamo=False)
    (MODEL/'thresholds.json').write_text(json.dumps(thresholds, indent=1)+'\n', newline='\n')
    summary = dict(device=torch.cuda.get_device_name(0) if device == 'cuda' else 'cpu', torch=torch.__version__, parameters=sum(p.numel() for p in export.parameters()),
                   train_boards=len(x), train_seeds=SPLITS['train'][0], validation_boards=len(vx), seed=SEED, thresholds=thresholds, history=history,
                   validation=dict(good_failed=int((risk[~bad] >= thresholds['fail']).sum()), good=int((~bad).sum()),
                                   defects_passed=int((risk[bad] < thresholds['pass']).sum()), defects=int(bad.sum()),
                                   review=int(((risk >= thresholds['pass']) & (risk < thresholds['fail'])).sum())))
    (MODEL/'training.json').write_text(json.dumps(summary, indent=1)+'\n', newline='\n')
    print(json.dumps(summary['validation']), thresholds)


if __name__ == '__main__':
    main()
