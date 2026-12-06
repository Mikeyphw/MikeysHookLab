"""Owner-adopted phone-only qualification scope (HF07).

Historical specimens and test code remain immutable; only routine device
acquisition is scoped. An optional standalone adaptive run can still use all
ten historical profiles. Unknown IDs and missing required phones fail closed.
"""
PHONE_CASES = {'api29-compact': 29, 'api29-standard': 29, 'api36-compact': 36, 'api36-360': 36, 'api36-390': 36, 'api36-393': 36, 'api36-landscape': 36}
WIDE_CASES = {'api36-600': 36, 'api36-840': 36, 'api36-tablet-landscape': 36}
ALL_CASES = {**PHONE_CASES, **WIDE_CASES}

def phone_viewport(viewport):
    # Smallest side distinguishes normal landscape phones from tablets.
    return min(viewport) < 600
