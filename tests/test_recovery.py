import copy
from fractions import Fraction
from pathlib import Path
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Event

from fastapi.testclient import TestClient

from backend.api import create_app, initial
from backend.models import CompletedVisit
from backend.planning import make_plan
from backend.recovery import recovery
from backend.reference import reference


class RecoveryChecks(unittest.TestCase):
    def test_one_limit_cannot_fix_both_constraints(self):
        shift=initial()
        shift.trucks[0].mass_limit=0
        shift.trucks[0].time_limit=0
        current=make_plan(shift)
        result=recovery(shift,current)
        self.assertEqual(result['deferred_urgent'],['A','B','C'])
        self.assertEqual(result['recommendations'],{'time_limit':[],'mass_limit':[]})

    def test_legacy_large_shift_can_be_reduced_without_losing_last_plan(self):
        from backend.storage import Store
        shift=initial()
        for i in range(5):
            shift.points.append(shift.points[-1].model_copy(update={'id':f'X{i}','mass':1000,'time':1000}))
        # Fixture represents an old, valid nine-point saved shift before the cap.
        legacy={'shift':shift.model_dump(),'plan':make_plan(shift,lambda _: {'M1':['A','B']})}
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'legacy.sqlite3'
            saved=Store(path).write(0,legacy)
            with TestClient(create_app(path)) as client:
                self.assertEqual(client.post('/api/recovery',json={'version':1}).status_code,422)
                self.assertEqual(client.get('/api/shift').json(),saved)
                body=copy.deepcopy(saved['shift']);body['points'].pop()
                response=client.put('/api/shift',json=body)
                self.assertEqual(response.status_code,200)
                self.assertEqual(response.json()['plan']['mass'],50)

    def test_busy_calculation_does_not_block_health_or_queue_another_job(self):
        from backend.planning import team_solver
        entered,release=Event(),Event()
        def controlled(shift):
            entered.set()
            if not release.wait(5): raise RuntimeError('test release timeout')
            return team_solver(shift)
        with tempfile.TemporaryDirectory() as temp, TestClient(create_app(Path(temp)/'busy.sqlite3',controlled)) as client:
            with ThreadPoolExecutor(max_workers=1) as pool:
                running=pool.submit(client.post,'/api/plan',json=initial().model_dump())
                try:
                    self.assertTrue(entered.wait(2))
                    self.assertEqual(client.get('/api/health').status_code,200)
                    self.assertEqual(client.post('/api/plan',json=initial().model_dump()).status_code,503)
                finally: release.set()
                self.assertEqual(running.result(timeout=5).status_code,200)

    def test_input_cap_and_completed_points_do_not_consume_it(self):
        from pydantic import ValidationError
        from backend.models import Shift
        shift=initial()
        shift.points=[shift.points[0].model_copy(update={'id':str(i)}) for i in range(201)]
        with self.assertRaisesRegex(ValidationError,'at most 200'):
            Shift.model_validate(shift.model_dump())
        shift.completed=[CompletedVisit(point_id='0',truck_id='M1',mass=30,time=15,fill=90,sequence=1)]
        accepted=Shift.model_validate(shift.model_dump())
        self.assertEqual(len(accepted.points),201)

    def test_required_breakdown_minimum_is_ten_minutes(self):
        shift = initial("fleet")
        shift.completed = [CompletedVisit(point_id="A",truck_id="M1",mass=30,time=15,fill=90,sequence=1)]
        shift.trucks[1].time_limit = 25
        current = make_plan(shift)
        result = recovery(shift,current)
        self.assertEqual(result["deferred_urgent"], ["B"])
        self.assertEqual(result["recommendations"]["mass_limit"], [])
        options = result["recommendations"]["time_limit"]
        self.assertEqual(len(options), 1)
        option = options[0]
        self.assertEqual((option["truck_id"], option["increase"], option["new_limit"]), ("M2",10,35))
        self.assertEqual((option["plan"]["urgent"],option["plan"]["mass"]), (3,75))
        self.assertEqual(option["plan"]["trucks"][1]["planned"], ["B","C"])
        self.assertEqual(shift.trucks[1].time_limit,25)
        shift.trucks[1].time_limit=34
        self.assertEqual(make_plan(shift,reference)["urgent"],2)

    def test_separate_mass_minimum_fractional_inputs_and_no_gain(self):
        shift=initial()
        shift.points=shift.points[:2]
        for p, mass in zip(shift.points,(.1,.2)):
            p.mass=mass;p.time=.1
        shift.trucks[0].mass_limit=.2
        shift.trucks[0].time_limit=1
        result=recovery(shift,make_plan(shift))
        self.assertEqual(result["recommendations"]["time_limit"],[])
        option=result["recommendations"]["mass_limit"][0]
        self.assertEqual((option["increase_exact"],option["new_limit"]),('1/10',.3))
        self.assertEqual(option["plan"]["urgent"],2)
        full=initial("fleet")
        self.assertEqual(recovery(full,make_plan(full))["recommendations"], {"time_limit":[],"mass_limit":[]})

    def test_each_integer_boundary_is_minimal_against_independent_oracle(self):
        from backend.experiment import scenarios
        for _, shift in list(scenarios())[:6]:
            current=make_plan(shift)
            forecast=recovery(shift,current)
            for field,options in forecast["recommendations"].items():
                for option in options:
                    reduced=shift.model_copy(deep=True)
                    truck=next(t for t in reduced.trucks if t.id==option["truck_id"])
                    setattr(truck,field,option["new_limit"]-1)
                    self.assertLessEqual(make_plan(reduced,reference)["urgent"],current["urgent"])
                    self.assertGreater(option["plan"]["urgent"],current["urgent"])

    def test_preview_is_read_only_and_apply_requires_current_version(self):
        with tempfile.TemporaryDirectory() as temp, TestClient(create_app(Path(temp)/'recovery.sqlite3')) as client:
            saved=client.post('/api/shift/reset',json={'version':0,'mode':'fleet'}).json()
            saved=client.post('/api/shift/complete',json={'version':1,'point_id':'A','truck_id':'M1'}).json()
            body=copy.deepcopy(saved['shift']);body['trucks'][1]['time_limit']=25
            saved=client.put('/api/shift',json=body).json()
            response=client.post('/api/recovery',json={'version':saved['shift']['version']})
            self.assertEqual(response.status_code,200)
            self.assertEqual(client.get('/api/shift').json(),saved)
            self.assertEqual(client.post('/api/recovery',json={'version':0}).status_code,409)
            option=response.json()['recommendations']['time_limit'][0]
            body=copy.deepcopy(saved['shift']);body['trucks'][1]['time_limit']=option['new_limit']
            applied=client.put('/api/shift',json=body)
            self.assertEqual(applied.status_code,200)
            self.assertEqual(applied.json()['plan']['urgent'],3)
            self.assertEqual(applied.json()['shift']['completed'],saved['shift']['completed'])
            self.assertEqual(client.put('/api/shift',json=body).status_code,409)
