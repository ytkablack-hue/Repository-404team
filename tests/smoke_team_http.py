"""Real HTTP acceptance. Only the disposable demo database is changed."""
import argparse
import json
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError


def run(base):
    rows=[]

    def request(method,path,body=None,demo=False,status=200):
        headers={"Content-Type":"application/json"}
        if demo:headers["X-GreenPulse-Workspace"]="demo"
        req=Request(base+"/api"+path,data=json.dumps(body).encode() if body is not None else None,headers=headers,method=method)
        try:
            with urlopen(req,timeout=20) as response:code=response.status;result=json.load(response)
        except HTTPError as error:code=error.code;result=json.load(error)
        assert code==status,(method,path,code,result)
        rows.append(dict(method=method,path=path,demo=demo,status=code,response=result))
        return result

    health=request("GET","/health");assert health["optimizer"]=="core.api.plan"
    before=request("GET","/snapshot")
    controls=request("GET","/control-runs");assert controls["passed"]==controls["total"]==9
    p=request("POST","/demo/load/1");assert (len(p["urgent_served"]),p["total_mass_kg"])==(2,45)
    r=request("POST","/core/compare_modes",{},True)
    assert (r["modes"]["A"]["urgent"],r["modes"]["C"]["urgent"])==(1,2)
    request("POST","/demo/load/2")
    p=request("POST","/trips/complete",dict(point_id="A",vehicle_id="V1",actual_mass_kg=30,actual_minutes=15),True)
    assert p["vehicle_loads"]["V1"]["actual_mass"]==30
    p=request("POST","/demo/load/3");assert (len(p["urgent_served"]),p["total_mass_kg"])==(2,65)
    unchanged=request("GET","/snapshot",demo=True)
    r=request("POST","/recovery",dict(version=p["version"]),True)
    assert r["recommendations"]["time_limit"][0]["increase"]==10
    assert unchanged==request("GET","/snapshot",demo=True)
    p=request("POST","/recovery/apply",dict(version=p["version"],truck_id="V2",dimension="time_limit"),True)
    assert (len(p["urgent_served"]),p["total_mass_kg"])==(3,75)
    request("POST","/demo/load/4")
    r=request("POST","/core/compare_modes",{},True)
    assert r["modes"]["C"]["mass_kg"]>r["modes"]["B"]["mass_kg"]
    risk=request("POST","/core/risk",{},True);assert 0<risk["p_all_ok"]<1
    good=request("GET","/snapshot",demo=True)
    points=request("GET","/points",demo=True);points[0]["fill_percent"]=101
    request("PUT","/points",points,True,422)
    assert good==request("GET","/snapshot",demo=True)
    p=request("POST","/demo/load/100")
    assert p["model"] in {"nn_v2","heuristic"} and p["optimal_guaranteed"] is False
    assert len(request("GET","/points",demo=True))==100
    request("POST","/core/validate",dict(shift={"points":"invalid"}),True,422)
    request("POST","/demo/load/2")
    snapshot=request("GET","/snapshot",demo=True)
    world=request("GET","/world",demo=True)
    if world["layout"] is None:
        layout=dict(seed=2031,bounds_radius=230,roads=[dict(id="road",type="road",x=0,y=0,z=0,sx=100,sy=.1,sz=10,color="#333")],sidewalks=[],buildings=[],parks=[],tree_trunks=[],tree_crowns=[],lamps=[])
        request("PUT","/world",layout,True)
    routes=request("GET","/routes",demo=True);assert len(routes)==2
    assert all(r["status"]=="running" for r in request("POST","/routes/start",{},True))
    for route in routes:request("PUT","/routes/"+route["id"]+"/status",dict(status="paused"),True)
    assert all(r["status"]=="paused" for r in request("GET","/routes",demo=True))
    assert snapshot==request("GET","/snapshot",demo=True)
    assert before==request("GET","/snapshot")
    output=dict(status="VERIFIED",base=base,main_unchanged=True,requests=rows)
    destination=Path(__file__).resolve().parents[1]/"docs/team/HTTP_CHECK.json"
    destination.write_text(json.dumps(output,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"{len(rows)} real HTTP requests passed; main snapshot unchanged; demo reset to scenario 2")


if __name__=="__main__":
    parser=argparse.ArgumentParser(__doc__);parser.add_argument('--url',default='http://127.0.0.1:8000')
    run(parser.parse_args().url.rstrip('/'))
