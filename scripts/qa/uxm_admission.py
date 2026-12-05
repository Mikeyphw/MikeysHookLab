"""F07 prospective admission controls, never approval or a replacement reference.

Strict typed journeys are validated before a device can receive them. Geometry
uses measured physical bounds; only integral density normalization is allowed.
"""
from __future__ import annotations
import math
import re
from qualification import require

FIXTURES = ('disconnected-debug', 'catalog-readback-debug', 'catalog-signed-readback-debug')
PREDICATES = {'text': str, 'contains': str, 'checked': bool, 'enabled': bool,
              'focused': bool, 'visible': bool, 'selected': bool, 'count': int,
              'action': str}
ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9:._ #/-]{0,159}\Z')

def string(v):
    return type(v) is str and 0 < len(v) <= 512 and '\x00' not in v

def native_step(s):
    require(type(s) is dict and type(s.get('op')) is str, 'Invalid native step')
    op = s['op']; fields = set(s)
    if op in ('back', 'recreate'):
        require(fields == {'op'}, 'Unexpected native lifecycle argument'); return
    require(type(s.get('id')) is str and ID.fullmatch(s['id']) is not None, 'Missing/invalid native view identity')
    if op == 'await':
        require(fields == {'op','id','contains'} and string(s['contains']), 'Await requires exact visible text witness'); return
    if op == 'expect':
        predicates = fields - {'op','id'}
        require(predicates and predicates <= PREDICATES.keys(), 'Unknown or empty native predicate')
        for k in predicates:
            require(type(s[k]) is PREDICATES[k], 'Invalid native predicate type '+k)
            if k in ('contains','action'): require(string(s[k]), 'Empty native predicate '+k)
            if k == 'text': require(len(s[k]) <= 512 and '\x00' not in s[k], 'Invalid text predicate')
        if 'count' in s:
            require(0 <= s['count'] <= 256, 'Invalid native count')
            require(predicates == {'count'} or s['count']==1, 'Ambiguous native count predicates')
    elif op == 'click':
        require(fields == {'op','id','action','destination'} and string(s['action']) and type(s['destination']) is str and ID.fullmatch(s['destination']), 'Click requires action identity and destination witness')
    elif op in ('text','check'):
        require(fields == {'op','id','value'} and type(s['value']) is (str if op=='text' else bool), 'Invalid native edit step')
        if op=='text': require(len(s['value']) <= 512 and '\x00' not in s['value'], 'Invalid native edit text')
    else: raise ValueError('Unknown native operation '+op)

def viewport(screen, density, insets, expected):
    require(type(screen) is list and len(screen)==2 and all(type(v) is int and 0<v<=8192 for v in screen), 'Invalid measured display')
    require(type(density) in (int,float) and math.isfinite(density) and density==int(density) and 1<=density<=4, 'Invalid measured density')
    require(type(insets) is list and len(insets)==4 and all(type(v) is int and 0<=v<=8192 for v in insets), 'Invalid measured insets')
    require(type(expected) is list and len(expected)==2 and all(type(v) is int and 0<v<=2048 for v in expected), 'Invalid expected viewport')
    l,t,r,b = insets; content=[screen[0]-l-r,screen[1]-t-b]
    require(content==[v*density for v in expected], 'Measured native content viewport mismatch; no resize-to-fit')
    return [l,t,screen[0]-r,screen[1]-b]

def target_screen(expected, density, insets):
    # Propose an actual display configuration, not resized screenshot bytes.
    require(len(expected)==2 and len(insets)==4, 'Invalid target geometry')
    screen=[int(expected[0]*density)+insets[0]+insets[2],int(expected[1]*density)+insets[1]+insets[3]]
    viewport(screen,density,insets,expected)
    return screen

def check_action(expected, observed):
    require('action' in expected and 'action' in observed and expected['action']==observed['action'], 'Native action identity mismatch')

def check_filter(expected, observed):
    if 'aria-pressed' in expected:
        require(expected['aria-pressed'] in ('true','false') and observed.get('aria-pressed')==expected['aria-pressed'], 'Selected filter state mismatch')

BROWSER_PREDICATES={'text':str,'contains':str,'visible':bool,'checked':bool,'focused':bool,'count':int,'attr':list,'value':str}
def browser_step(s):
    require(type(s) is dict and string(s.get('selector')) and type(s.get('op')) is str,'Invalid browser step')
    op=s['op'];fields=set(s)-{'op','selector'}
    if op=='expect':
        require(fields and fields<=BROWSER_PREDICATES.keys(),'Unknown or empty browser predicate')
        for k in fields:
            v=s[k];require(type(v) is BROWSER_PREDICATES[k],'Invalid browser predicate type '+k)
            if k=='count':require(0<=v<=256 and (len(fields)==1 or v==1),'Ambiguous/invalid browser count')
            if k=='attr':require(len(v)==2 and all(type(x) is str for x in v),'Invalid browser attribute predicate')
    elif op=='click':require(not fields,'Unexpected browser click argument')
    elif op in ('fill','select','check'):require(fields=={'value'} and type(s['value']) is (bool if op=='check' else str),'Invalid browser edit')
    else:raise ValueError('Unknown browser operation '+op)
