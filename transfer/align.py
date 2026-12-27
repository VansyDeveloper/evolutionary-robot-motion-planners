"""Estimate transverse pin misalignment from optical depth and an encoder estimate of height."""
import numpy as np
def residual(sensor,depth,face,normal,axis,grip):
    # Project the two lower prong surfaces into the receptacle frame.
    dist=grip[2]-.0032-sensor.eye[2]
    if not .08<dist<.12:return None
    iy,ix=np.nonzero((depth>dist-.0016)&(depth<dist+.0003))
    if len(ix)<24:return None
    pts=sensor.to_world(np.column_stack([ix,iy]),dist)-face
    a=pts@axis; b=pts@normal
    gate=(a>-.046)&(a<-.037)
    edge=1 if (face-sensor.eye)@normal>0 else -1
    offsets=[]
    for sign in (-1,1):
        lateral=b[gate & (abs(b-sign*.007)<.0037)]-sign*.007
        if len(lateral)<8:return None
        # The edge away from the camera is less affected by vertical side faces.
        offsets.append(edge*(np.percentile(edge*lateral,98)-.00071))
    return float(np.mean(offsets))

