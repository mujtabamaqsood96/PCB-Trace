"""Optional operator-invoked reader check. No PLC writes, recording or network."""
import argparse
from time import monotonic
import cv2
from .reader import read


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--camera',type=int,required=True,help='Local camera index')
    args=parser.parse_args()
    cam=cv2.VideoCapture(args.camera)
    try:
        if not cam.isOpened():raise RuntimeError('Camera unavailable')
        print('Show each printed label separately. Press Q to stop.')
        until=monotonic()+60
        last=count=0
        while monotonic()<until:
            ok,img=cam.read()
            if not ok:raise RuntimeError('Frame unavailable')
            token=read(img)
            count=count+1 if token==last else 1
            if count==3 and token:print(f'PCB-{token:03}',flush=True)
            last=token
            text=f'PCB-{token:03}' if token and count>=3 else 'Show one label'
            cv2.putText(img,text,(20,42),cv2.FONT_HERSHEY_SIMPLEX,1,(0,215,95),2)
            cv2.imshow('Local label check | Q to quit',img)
            if cv2.waitKey(10)&255 in (27,ord('q'),ord('Q')):break
    finally:
        cam.release()
        cv2.destroyAllWindows()

if __name__=='__main__':main()

