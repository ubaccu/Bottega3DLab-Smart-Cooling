"""Offline candidate-patch checks; no Klipper module imports or hardware access."""
import ast
import hashlib
import logging
import math
import os
import random
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
import importlib.util

ROOT=Path(__file__).resolve().parents[1]
BACKUPS=Path(os.environ.get('COOLING_CANDIDATE_DIR',ROOT.parent))
HASHES=dict((n,h) for h,n in (line.split() for line in (ROOT/'docs/candidate-sha256.txt').read_text().splitlines()))

def adapter(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'feature-prototypes'/ (name+'.py'))
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod
MB=adapter('mainboard_adapter').MainboardAdapter
TOP=adapter('top_cover_adapter').cooling_policy

def methods(src,cls,names):
    tree=ast.parse(src)
    body=next(c.body for c in tree.body if isinstance(c,ast.ClassDef) and c.name==cls)
    selected=[f for f in body if isinstance(f,ast.FunctionDef) and f.name in names]
    assert len(selected)==len(names)
    ns={'math':math,'logging':logging,'PIN_MIN_TIME':.1,'MODE_COOL_CHAMBER':1,'DEFAULT_EXHAUST_FAN_DELAY_TIME':180,'DEFAULT_PURIFIER_CONFIG':{}}
    exec(compile(ast.Module(body=selected,type_ignores=[]),'candidate-methods','exec'),ns)
    return type(cls,(),{f.name:ns[f.name] for f in selected})

@unittest.skipUnless(all((BACKUPS/n).is_file() for n in HASHES),'candidate backups absent; set COOLING_CANDIDATE_DIR')
class CandidateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources={}
        for name,expected in HASHES.items():
            raw=(BACKUPS/name).read_bytes();assert hashlib.sha256(raw).hexdigest()==expected
            with tempfile.TemporaryDirectory() as td:
                file=Path(td)/name.removesuffix('.bak');file.write_bytes(raw)
                patchfile=ROOT/'base-proposals'/(file.name+'.patch')
                cmd=['patch','--batch','--fuzz=0',str(file),str(patchfile)]
                subprocess.run(cmd,check=True,capture_output=True)
                new=file.read_text();compile(new,file.name,'exec')
                subprocess.run(cmd[:1]+['-R']+cmd[1:],check=True,capture_output=True)
                assert file.read_bytes()==raw
                cls.sources[file.name]=(raw.decode(),new)
        mbnames=['callback'];topnames=['_setup_cool_chamber_mode','_handle_cool_chamber_mode']
        cls.M0=methods(cls.sources['heater_fan.py'][0],'PrinterHeaterFan',mbnames)
        cls.M1=methods(cls.sources['heater_fan.py'][1],'PrinterHeaterFan',mbnames+['register_cooling_policy','_apply_cooling_policy'])
        cls.T0=methods(cls.sources['purifier.py'][0],'Purifier',topnames)
        cls.T1=methods(cls.sources['purifier.py'][1],'Purifier',topnames+['register_cooling_policy'])

    def mb(self,C,heater=(30.,0.),cpu=49.,driver=50.,state='printing',guard=None,guard_speed=.8):
        f=C();f._cooling_policy=None;f._cooling_policy_locked=False;f._cooling_policy_error=False;f.fan_name='power_fan'
        f.heaters=[NS(get_temp=lambda t:heater)]*4;f.temp_speed_table=[(9999,260,1,3,1),(9999,45,1,1,.6)];f.stepped_temp_table=None
        f.original_fan_speed=None;f.min_speed=0.;f.last_speed=-1.;f.external_temp_sensor=None if guard is None else NS(get_temp=lambda t:(guard,0))
        f.external_temp_guard_range=[(10,60)];f.external_temp_hysteresis=2.5;f.external_temp_guard_fan_speed=guard_speed;f.external_temp_in_guard_mode=False
        objs={'stepper_enable':NS(get_status=lambda t:{'steppers':{'stepper_x':state=='printing','stepper_y':state=='printing'}}),
              'heaters':NS(lookup_heater=lambda n:NS(get_temp=lambda t:(30.,0.))), 'print_stats':NS(get_status=lambda t:{'state':state}),
              'temperature_sensor Rockchip':NS(get_status=lambda t:{'temperature':cpu})}
        for n in ('stepper_x','stepper_y'):objs['tmc2240 '+n]=NS(get_status=lambda t:{'temperature':driver,'drv_status':{}})
        f.printer=NS(lookup_object=lambda n:objs[n],get_reactor=lambda:NS(monotonic=lambda:10))
        f.writes=[];f.fan=NS(get_mcu=lambda:NS(estimated_print_time=lambda t:t),set_speed=lambda t,v:f.writes.append((t,v)))
        return f

    def top(self,C,temp=36.,speed=.6):
        f=C();f._cooling_policy=None;f._cooling_policy_locked=False;f._cooling_policy_error=False;f._cooling_decrement_configured=False
        f.average_temperature=temp;f.desired_critical_min_temp_diff=1.;f.dynamic_fan_control_default=1;f.external_temp_sensor=object()
        f.print_stats=NS(state='printing');f.v_sd=NS(is_cmd_from_sd=lambda:True);f.config_info={'exhaust_delay_time':0};f.purifier_mode=1
        f.desired_chamber_temp=42.;f.critical_chamber_temp=48.;f.exhaust_fan_speed_threshold=.2;f.dynamic_fan_control=1
        f.critical_temp_reported=False;f.cool_check_last_temp=temp-1;f.cool_check_last_adjust_temp=temp-1;f.cool_check_timeout_time=240
        f.dynamic_fan_power_adjust_time=0;f.dynamic_fan_power_adjust_interval=50.;f.dynamic_fan_power_decrement=.05;f.cooling_fan_power_start_increment=0.
        f.preheat_wait_enabled=False;f.cool_check_timeout_interval=240;f.writes=[];f.infos=[];f.alarms=[];f.speed=speed
        f._exhaust_fan=NS(get_speed=lambda:f.speed,get_max_power=lambda:1.,off_below=.1)
        def set_speed(v):f.speed=v;f.writes.append(v)
        f.set_exhaust_fan_speed=set_speed;f.set_inner_fan_speed=lambda v:None;f._reset_chamber_mode=lambda:None
        f._trigger_cooling_alarm=lambda:f.alarms.append(True)
        f.printer=NS(update_snapmaker_config_file=lambda *a:None);f.config_path='unused'
        args={'FAN_SPEED':.6,'DESIRE_TEMP':42.,'ALARM_TEMP':48.,'DELAY_OFF':0}
        g=NS(get_float=lambda k,d,**kw:args.get(k,d),get_int=lambda k,d,**kw:args.get(k,d),get=lambda k,d:args.get(k,d),respond_info=f.infos.append)
        return f,g

    def test_patch_roundtrip(self):
        self.assertEqual(len(self.sources),2)

    def test_mainboard_no_hook(self):
        for heater in [(30,0),(60,220),(250,270)]:
            for guard in (None,5,50,70):
                a=self.mb(self.M0,heater,guard=guard);b=self.mb(self.M1,heater,guard=guard)
                for t in (0,1,2):
                    self.assertEqual(a.callback(t),b.callback(t));self.assertEqual(a.writes,b.writes)
                    self.assertEqual(a.external_temp_in_guard_mode,b.external_temp_in_guard_mode)

    def test_mainboard_active(self):
        f=self.mb(self.M1,(60,220));f.register_cooling_policy('test',MB());f.callback(0);self.assertEqual(f.last_speed,.4)
        f=self.mb(self.M1,(60,220),guard=70);f.register_cooling_policy('test',MB());f.callback(0);self.assertEqual(f.last_speed,.8)
        f=self.mb(self.M1,(250,270));f.register_cooling_policy('test',lambda *a,**kw:.2);f.callback(0);self.assertEqual(f.last_speed,1.)

    def test_mainboard_failed_policy(self):
        f=self.mb(self.M1,(60,220));f.register_cooling_policy('test',lambda *a,**kw:float('nan'))
        with self.assertLogs(level='ERROR'):f.callback(0)
        self.assertEqual(f.last_speed,1.)

    def test_exclusive_registration(self):
        for f in [self.mb(self.M1),self.top(self.T1)[0]]:
            f.register_cooling_policy('a',lambda *a:None)
            with self.assertRaises(ValueError):f.register_cooling_policy('b',lambda *a:None)
        f=self.mb(self.M1);f._cooling_policy_locked=True
        with self.assertRaises(ValueError):f.register_cooling_policy('a',lambda *a:None)
        f=self.mb(self.M1);f.fan_name='other'
        with self.assertRaises(ValueError):f.register_cooling_policy('a',lambda *a:None)

    def test_top_no_hook(self):
        for temp in (30,35,36,39,42,45,48,50):
            for speed in (.2,.6,1.):
                a,g=self.top(self.T0,temp,speed);b,h=self.top(self.T1,temp,speed)
                a._setup_cool_chamber_mode(g);b._setup_cool_chamber_mode(h)
                self.assertEqual(a.infos,b.infos);self.assertEqual(a.writes,b.writes)
                for t in (1,52,103,251):
                    a._handle_cool_chamber_mode(t);b._handle_cool_chamber_mode(t)
                    self.assertEqual(a.writes,b.writes);self.assertEqual(a.alarms,b.alarms)
                    self.assertEqual(a.cool_check_timeout_time,b.cool_check_timeout_time)

    def test_top_active(self):
        f,g=self.top(self.T1,36.);f.register_cooling_policy('test',TOP);f._setup_cool_chamber_mode(g)
        self.assertEqual((f.speed,f.desired_chamber_temp,f.critical_chamber_temp),(.2,35,40))
        f._handle_cool_chamber_mode(1);self.assertAlmostEqual(f.speed,.36)
        f.average_temperature=32;f._handle_cool_chamber_mode(52);self.assertAlmostEqual(f.speed,.26)
        f.average_temperature=40;f._handle_cool_chamber_mode(103);self.assertEqual(f.speed,1.)
        f,g=self.top(self.T1,41.);f.register_cooling_policy('test',TOP);f._setup_cool_chamber_mode(g)
        self.assertEqual(f.speed,1.);self.assertEqual(f.exhaust_fan_speed_threshold,.2)

    def test_top_manual_and_failure(self):
        f,g=self.top(self.T1);f.v_sd.is_cmd_from_sd=lambda:False;f.register_cooling_policy('test',TOP);f._setup_cool_chamber_mode(g)
        self.assertEqual((f.speed,f.desired_chamber_temp,f.critical_chamber_temp),(.6,42,48))
        f,g=self.top(self.T1);f.register_cooling_policy('test',lambda *a:float('nan'))
        with self.assertLogs(level='ERROR'):f._setup_cool_chamber_mode(g)
        self.assertEqual((f.speed,f.desired_chamber_temp,f.critical_chamber_temp),(.6,42,48))
        with self.assertLogs(level='ERROR'):f._handle_cool_chamber_mode(1)
        self.assertEqual(f.speed,1.)
