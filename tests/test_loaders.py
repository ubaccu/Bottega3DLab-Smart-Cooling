"""Test candidate feature registration in a fake Klipper package, not on hardware."""
import importlib
import json
import sys
import types
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[1]
FEATURES=ROOT/'feature-candidates'

def module(feature, name):
    package='fake_'+name
    pkg=types.ModuleType(package)
    pkg.__path__=[str(FEATURES/feature/'files/klipper/klippy/extras')]
    sys.modules[package]=pkg
    return importlib.import_module(package+'.'+name)

MB=module('smart-mainboard-cooling','b3d_smart_mainboard')
TOP=module('smart-top-cover-cooling','b3d_smart_top_cover')

class Printer:
    def __init__(self, objects):
        self.objects=objects
        self.events={}
    def lookup_object(self,name,default=None):
        return self.objects.get(name,default)
    def register_event_handler(self,name,cb):
        self.events[name]=cb
    def connect(self):
        self.events['klippy:connect']()

class Door:
    def __init__(self):
        self.calls=[]
    def register_cooling_policy(self,owner,callback):
        if self.calls:
            raise ValueError('occupied')
        self.calls.append((owner,callback))

class LoaderTests(unittest.TestCase):
    def load(self,mod,objects):
        p=Printer(objects)
        extra=mod.load_config(SimpleNamespace(get_printer=lambda:p))
        self.assertFalse(extra.registered)
        p.connect()
        return p,extra

    def test_mainboard_registration_and_tick(self):
        door=Door()
        p,extra=self.load(MB,{'heater_fan power_fan':door,'temperature_sensor Rockchip':object()})
        self.assertTrue(extra.registered)
        p.connect()
        self.assertEqual(len(door.calls),1)
        s=dict(steppers={'stepper_x':True,'stepper_y':True},bed=(60,60),hotends=[(220,220)]*4,print_state='printing',probing=False,cpu_temp=49.,drivers={n:{'temperature':50.,'drv_status':{}} for n in ('stepper_x','stepper_y')})
        self.assertEqual(door.calls[0][1](0,.6,s,guard_floor=0,guard_fault=False),.4)
        s['print_state']='complete'
        self.assertEqual(door.calls[0][1](1,0,s,guard_floor=0,guard_fault=False),1.)
        self.assertEqual(door.calls[0][1](31,0,s,guard_floor=0,guard_fault=False),.6)

    def test_mainboard_missing_sensor_and_missing_door(self):
        door=Door()
        for objs in ({'heater_fan power_fan':door},{'temperature_sensor Rockchip':object()},{'temperature_sensor Rockchip':object(),'heater_fan power_fan':object()}):
            with self.assertLogs(level='WARNING'):
                _,extra=self.load(MB,objs)
            self.assertFalse(extra.registered)
        self.assertEqual(door.calls,[])

    def test_top_cover_registration_and_preset(self):
        door=Door()
        p,extra=self.load(TOP,{'purifier':door})
        self.assertTrue(extra.registered)
        p.connect()
        self.assertEqual(len(door.calls),1)
        f=door.calls[0][1]
        v=dict(fan_speed=.6,desired=42.,alarm=48.,delay_off=0,dynamic=True,from_print=True,explicit_dynamic=False,hardware_ready=True,temperature=30.,off_below=.1,max_power=1.,min_temp_diff=1.)
        self.assertEqual(f('preset',v),(.2,35.,40.,.2))
        v.update(desired=45.,alarm=51.)
        self.assertEqual(f('preset',v),(.2,45.,51.,.2))
        v['from_print']=False
        self.assertIsNone(f('preset',v))

    def test_top_cover_official_present_or_no_door(self):
        door=Door()
        for objs in ({'purifier':door,'u1_top_cover':object()},{},{'purifier':object()}):
            with self.assertLogs(level='WARNING'):
                _,extra=self.load(TOP,objs)
            self.assertFalse(extra.registered)
        self.assertEqual(door.calls,[])

    def test_occupied_door_not_replaced(self):
        for mod,objects,name in [(MB,{'temperature_sensor Rockchip':object()},'heater_fan power_fan'),(TOP,{},'purifier')]:
            door=Door(); original=lambda *a:0
            door.register_cooling_policy('existing',original)
            objects[name]=door
            with self.assertLogs(level='ERROR'):
                _,extra=self.load(mod,objects)
            self.assertFalse(extra.registered)
            self.assertEqual(door.calls,[('existing',original)])

    def test_manifest_structure_and_local_files(self):
        for candidate in FEATURES.iterdir():
            m=json.loads((candidate/'manifest.candidate.json').read_text())
            self.assertEqual(m['channel'],'experiment')
            self.assertEqual(m['publisher'],'PLACEHOLDER')
            self.assertTrue(m['version'].endswith('-pre'))
            self.assertNotIn('klipper-source',m['permissions'])
            self.assertNotIn('instrument',m['install'])
            self.assertTrue(all((candidate/e['src']).is_file() for e in m['install']['place']))
            self.assertFalse((candidate/'manifest.json').exists())
            self.assertEqual(m['install']['restart'],['klipper'])
            if candidate.name=='smart-mainboard-cooling':
                self.assertIn('cpu-temp-sensor',[x['service'] for x in m['require']])
            else:
                self.assertIn('u1-top-cover',m['conflicts'])
