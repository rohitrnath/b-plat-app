import torch, torchvision as tv
from torch import nn
from PIL import Image
from score import *
import time, hashlib

torch.set_num_threads(3)


class Net(nn.Module):
    def __init__(self):
        super().__init__()
        self.backbone = tv.models.resnet50(weights=None)
        self.backbone.fc = nn.Identity()
        self.trunk = nn.Sequential(nn.Linear(2048, 512))
        self.presence_head = nn.Linear(512, len(vocab))
        self.grams_head = nn.Linear(512, len(vocab))
        f = Path("nutriingredientnet_v2.pt")
        if (
            hashlib.sha256(f.read_bytes()).hexdigest()
            != "3bc8b5c1077497ccd59b677063966dedfc972e6511b9a848ab6f6bef7038d90a"
        ):
            raise ValueError("unexpected checkpoint")
        self.load_state_dict(torch.load(f, map_location="cpu", weights_only=True))
        self.eval()

    @torch.inference_mode()
    def run(self, im, act="relu", crop=False):
        T = tv.transforms
        resize = (
            T.Compose([T.Resize(320), T.CenterCrop(320)])
            if crop
            else T.Resize((320, 320))
        )
        x = T.Compose(
            [
                resize,
                T.ToTensor(),
                T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
            ]
        )(im.convert("RGB"))
        z = getattr(torch.nn.functional, act)(self.trunk(self.backbone(x[None])))
        p = self.presence_head(z).sigmoid()[0].numpy()
        g = nn.functional.softplus(self.grams_head(z))[0].numpy()
        return p, g


if __name__ == "__main__":
    model = Net()
    data = labels()
    ids = Path("train.txt").read_text().split()
    for crop in [False, True]:
        for act in ["relu", "gelu", "silu"]:
            pred = {}
            for i in ids:
                p, g = model.run(Image.open("images/" + i + ".png"), act, crop)
                pred[i] = g * (p >= 0.85)
            print(act, crop, score(ids, pred, data), flush=True)
