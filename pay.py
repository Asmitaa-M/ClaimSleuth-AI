"""Payment normalization. REF values are ILLUSTRATIVE and NOT CMS-verified: replace from IPPS Table 5."""
VERIFIED = False
REF = {"871": (1.9, 4.7), "470": (1.9, 2.2), "291": (1.3, 3.9), "064": (1.8, 4.5)}  # (weight, GMLOS)
BASE = 6500.0
def benchmark(drg): return round(REF[drg][0]*BASE, 2) if drg in REF else None
def normalize(rate, method, drg, gross=None):
    """Return (dollars_per_case or None, formula or reason)."""
    if method == "case_rate": return rate, "case rate used as is"
    if method == "per_diem":
        if drg not in REF: return None, "per diem needs a length of stay for this DRG"
        return round(rate*REF[drg][1], 2), f"per diem x GMLOS {REF[drg][1]}"
    if method == "pct_charge":
        if not gross: return None, "percent of charges needs gross charge per case"
        if not 0 < rate <= 1: return None, "percentage must be a fraction between 0 and 1"
        return round(rate*gross, 2), "percentage x gross charge per case"
    return None, f"unsupported payment method '{method}'"
