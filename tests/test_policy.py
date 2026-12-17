import ast
import hashlib
import math
import os
import random
import textwrap
import unittest
import zipfile

from pathlib import Path
from types import SimpleNamespace as NS
from smart_mainboard.policy import MainboardPolicy, Sample
from smart_top_cover.policy import native_preset, next_speed, Preset


def sample(state='standby', cpu=49., driver=None, bed=(30.,0.), hotend=(30.,0.), alarm=False):
    enabled=state in ('printing','paused')
    return Sample({'stepper_x':enabled,'stepper_y':enabled}, bed, [hotend]*4,
                  state, False, cpu, {n:{'temperature':driver,'drv_status':{'otpw':alarm}}
                  for n in ('stepper_x','stepper_y')})


def preset(**changes):
    args=dict(fan_speed=.6, desired=42., alarm=48., delay_off=0, dynamic=True,
              from_print=True, explicit_dynamic=False, hardware_ready=True,
              temperature=30., off_below=.1, max_power=1., min_temp_diff=1.)
    args.update(changes)
    return args


class PolicyTests(unittest.TestCase):
    def test_idle_hysteresis(self):
        p=MainboardPolicy()
        for t,cpu,expected in [(0,49,0),(1,55,.4),(2,53,.4),(3,52,0)]:
            self.assertEqual(p.demand(t,0,sample(cpu=cpu)),expected)

    def test_print_cooldown(self):
        p=MainboardPolicy()
        self.assertEqual(p.demand(0,.6,sample('printing',driver=55)),.4)
        for t,expected in [(1,1),(30,1),(31,.6),(60,.6),(61,.4)]:
            self.assertEqual(p.demand(t,0,sample('complete',bed=(58,0),hotend=(81,0))),expected)
        self.assertEqual(p.demand(62,0,sample('complete')),.4)  # cached driver at 55 C
        self.assertEqual(p.demand(180,0,sample('complete')),0)

    def test_fault_recovery(self):
        p=MainboardPolicy()
        for t,driver,expected in [(0,None,1),(1,50,1),(5,50,1),(6,50,.4)]:
            self.assertEqual(p.demand(t,.6,sample('printing',driver=driver)),expected)

    def test_native_full_alarm_guard(self):
        for native,s,guard,fault in [(1,sample(),0,False),(0,sample(alarm=True),0,False),
              (0,sample(),1,False),(0,sample(),0,True),(0,sample(cpu=float('nan')),0,False)]:
            self.assertEqual(MainboardPolicy().demand(0,native,s,guard_floor=guard,guard_fault=fault),1)

    def test_high_load(self):
        self.assertEqual(MainboardPolicy().demand(0,.8,sample('printing',driver=50,bed=(75,80))),.8)

    def test_driver_cache(self):
        p=MainboardPolicy()
        self.assertEqual(p.demand(0,.6,sample('printing',driver=70)),.8)
        self.assertEqual(p.demand(1,0,sample('complete')),1)
        self.assertEqual(p.demand(61,0,sample('complete')),.8)
        self.assertEqual(p.demand(180,0,sample('complete')),0)

    def test_presets(self):
        self.assertEqual(native_preset(**preset()),Preset(.2,35,40,.2))
        self.assertEqual(native_preset(**preset(desired=45,alarm=51)),Preset(.2,45,51,.2))
        self.assertEqual(native_preset(**preset(temperature=41)),Preset(.2,35,40,1.))

    def test_preset_exclusions(self):
        for change in [dict(from_print=False),dict(explicit_dynamic=True),dict(dynamic=False),
                       dict(hardware_ready=False),dict(temperature=None),dict(temperature=float('nan')),
                       dict(off_below=.3),dict(max_power=.9),dict(fan_speed=.7),dict(delay_off=30),
                       dict(desired=44),dict(min_temp_diff=6)]:
            self.assertIsNone(native_preset(**preset(**change)))

    def test_chamber_cycle(self):
        args=dict(desired=35,critical=40,minimum=.2,maximum=1.)
        for cur,prev,temp,expect in [(.2,34,36,.36),(.36,36,36,.36),(.36,36,37,.62),
                                    (.63,35,33,.53),(.23,34,32,.2),(.2,39,40,1.)]:
            self.assertAlmostEqual(next_speed(current=cur,previous_temp=prev,temperature=temp,**args),expect)


# Regression against exact archived reference, without executing the device module.
archive=Path(os.environ.get('COOLING_REFERENCE_ZIP', Path(__file__).resolve().parents[2]/'Bottega3DLab_Smart-Cooling_2.0_U1_tested_2026-12-17.zip'))

def get_method(tree,cls,name):
    return next(f for c in tree.body if isinstance(c,ast.ClassDef) and c.name==cls for f in c.body if isinstance(f,ast.FunctionDef) and f.name==name)

@unittest.skipUnless(archive.is_file(),'reference ZIP missing; set COOLING_REFERENCE_ZIP')
class ReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with zipfile.ZipFile(archive) as z:
            mb=z.read('heater_fan.py'); top=z.read('purifier.py')
        assert hashlib.sha256(mb).hexdigest()=='18f6c31b56a3912cabb016e80a90ddb791142456b560ec1454a30a20032970bc'
        assert hashlib.sha256(top).hexdigest()=='b603b27fc4060555491ff13542240b2791e539849ef210f402d25718ad9928fd'
        tree=ast.parse(mb); ns={'math':math}
        funcs=[get_method(tree,'PrinterHeaterFan',n) for n in ('_smart_mainboard_cooldown','_smart_mainboard_speed','_smart_mainboard_stabilize')]
        exec(compile(ast.Module(body=funcs,type_ignores=[]),'reference','exec'),ns)
        cls.Ref=type('Ref',(),{f.name:ns[f.name] for f in funcs})
        init=get_method(tree,'PrinterHeaterFan','__init__')
        cls.init_state=compile(ast.Module(body=[s for s in init.body if isinstance(s,ast.Assign) and isinstance(s.targets[0],ast.Attribute) and s.targets[0].attr.startswith('_smart_mainboard_')],type_ignores=[]),'ref-init','exec')
        cls.top=top.decode()
        fn=get_method(ast.parse(top),'Purifier','_smart_native_cooling_preset')
        ns={'math':math};exec(compile(ast.Module(body=[fn],type_ignores=[]),'ref-preset','exec'),ns)
        cls.ref_preset=staticmethod(ns[fn.name])
        code=cls.top[cls.top.index('                        if self.average_temperature >= self.critical_chamber_temp:'):cls.top.index('                        if abs(target_speed - exhaust_fan_speed) > 0.0001:')]
        cls.ref_chamber=compile(textwrap.dedent(code),'ref-chamber','exec')

    def test_mainboard_reference_trace(self):
        p=MainboardPolicy(); r=self.Ref();exec(self.init_state,{'self':r})
        rng=random.Random(42)
        for t in range(2400):
            state=['standby','printing','paused','complete'][t//120%4]
            s=sample(state,rng.choice([49,52,55,59,61,65,70,76,None]),rng.choice([None,50,60,67,75]),
                     rng.choice([(30,0),(58,0),(65,65),(80,90)]),rng.choice([(30,0),(81,0),(220,220),(250,250)]),rng.random()<.03)
            native=rng.choice([0,.6,.8,1]); guard=rng.choice([0,0,.7,1]); fault=rng.random()<.03
            objs={'stepper_enable':NS(get_status=lambda t:{'steppers':s.steppers}),
                  'heaters':NS(lookup_heater=lambda n:NS(get_temp=lambda t:s.bed)),
                  'print_stats':NS(state=s.print_state),
                  'temperature_sensor Rockchip':NS(get_status=lambda t:{'temperature':s.cpu_temp})}
            for k,v in s.drivers.items():objs['tmc2240 '+k]=NS(get_status=lambda t,v=v:v)
            r.printer=NS(lookup_object=lambda n:objs[n]);r.heaters=[NS(get_temp=lambda t,h=h:h) for h in s.hotends]
            r.original_fan_speed=1 if s.probing else None;r.min_speed=s.min_speed
            want=r._smart_mainboard_speed(t,native)
            if native>=1:r._smart_mainboard_fault=False;want=1
            if guard>=1:r._smart_mainboard_fault=False
            want=max(want,guard)
            if fault:r._smart_mainboard_fault=True;want=1
            want=max(r._smart_mainboard_stabilize(t,want),r._smart_mainboard_cooldown_floor)
            self.assertEqual(p.demand(t,native,s,guard_floor=guard,guard_fault=fault),want, f't={t}')

    def test_chamber_reference_grid(self):
        for desired,critical in [(35,40),(45,51)]:
            for temp in range(25,55):
                for prev in (temp-1,temp,temp+1):
                    for cur in (.2,.23,.36,.63,1):
                        s=NS(average_temperature=temp,critical_chamber_temp=critical,cool_check_last_adjust_temp=prev,
                             dynamic_fan_power_decrement=.10,cooling_fan_power_start_increment=0.)
                        ns=dict(self=s,exhaust_fan_speed=cur,target_speed=cur,min_speed=.2,max_speed=1.,
                                lower_bound=desired,upper_bound=critical,SMART_CHAMBER_COOLING_HYSTERESIS=2.)
                        exec(self.ref_chamber,ns)
                        want=ns['target_speed'] if abs(ns['target_speed']-cur)>.0001 else cur
                        self.assertEqual(next_speed(current=cur,previous_temp=prev,temperature=temp,desired=desired,
                                                   critical=critical,minimum=.2,maximum=1.),want)

    def test_preset_reference_grid(self):
        for desired,alarm in [(42,48),(45,51),(35,40),(44,50)]:
            for temperature in (30,40,51,None,float('nan')):
                for from_print in (True,False):
                    for explicit in (True,False):
                        args=preset(desired=desired,alarm=alarm,temperature=temperature,from_print=from_print,explicit_dynamic=explicit)
                        s=NS(smart_chamber_cooling=True,v_sd=NS(is_cmd_from_sd=lambda:from_print),print_stats=NS(state='printing'),
                             external_temp_sensor=object(),_exhaust_fan=NS(off_below=.1,get_max_power=lambda:1.),
                             average_temperature=temperature,desired_critical_min_temp_diff=1.)
                        g=NS(get=lambda k,d:1 if explicit else d)
                        want=self.ref_preset(s,g,.6,desired,alarm,0,True)
                        got=native_preset(**args)
                        self.assertEqual(None if got is None else (got.minimum,got.desired,got.critical),want)

if __name__=='__main__':unittest.main()
