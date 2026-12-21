# SPDX-License-Identifier: GPL-3.0-only
import math

def lane_for(parts,lanes):
    for index,occupied in enumerate(lanes):
        if not any(a<d and c<b for a,b in parts for c,d in occupied):
            occupied.extend(parts);return index
    lanes.append(list(parts));return len(lanes)-1

def curved_arrow(cx,cy,radius,start,end,width,strand=1):
    """Angles in radians; an integrated head follows the circular backbone."""
    first,last=(start,end) if strand==1 else (end,start)
    direction=1 if strand==1 else -1
    head=min(abs(last-first)*.35,max(6,width)/max(radius,1))
    neck=last-direction*head
    def point(r,a):return (cx+r*math.cos(a),cy+r*math.sin(a))
    steps=max(2,math.ceil(abs(neck-first)*radius/3))
    outer=[point(radius+width/2,first+(neck-first)*i/steps) for i in range(steps+1)]
    inner=[point(radius-width/2,neck+(first-neck)*i/steps) for i in range(steps+1)]
    points=outer+[point(radius+width*.85,neck),point(radius,last),point(radius-width*.85,neck)]+inner
    return [value for p in points for value in p]


def unique_features(features):
    result=[];seen=set()
    for feature in features:
        if feature.type=='primer_bind' and feature.location:
            key=(str(feature.location),tuple(feature.qualifiers.get('label',[])),tuple(feature.qualifiers.get('sequence',[])))
            if key in seen:continue
            seen.add(key)
        result.append(feature)
    return result
