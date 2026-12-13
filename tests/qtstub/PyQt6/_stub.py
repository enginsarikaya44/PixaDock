"""PyQt6'yı taklit eden minimal sahte sınıflar: import zamanı hatalarını yakalamak için."""
class _Meta(type):
    def __getattr__(cls, name):
        if name.startswith("__"): raise AttributeError(name)
        d = _Meta(name, (_Base,), {}); type.__setattr__(cls, name, d); return d
    def __or__(cls, other): return cls
    def __ror__(cls, other): return cls
class _Base(metaclass=_Meta):
    def __init__(self, *a, **k): pass
    def __getattr__(self, name):
        if name.startswith("__"): raise AttributeError(name)
        return _Base()
    def __call__(self, *a, **k): return _Base()
    def __or__(self, o): return self
    def __ror__(self, o): return self
def make_getattr(modname):
    cache = {}
    def __getattr__(name):
        if name.startswith("__"): raise AttributeError(name)
        if name not in cache: cache[name] = _Meta(name, (_Base,), {})
        return cache[name]
    return __getattr__
