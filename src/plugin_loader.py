import importlib.util
import os
from typing import List, Callable, Tuple

from .effect_base import Effect


def load_effect_plugins(plugins_dir: str) -> List[Effect]:
    effects: List[Effect] = []
    if not os.path.isdir(plugins_dir):
        return effects

    for name in os.listdir(plugins_dir):
        sub = os.path.join(plugins_dir, name)
        if not os.path.isdir(sub):
            continue
        effect_py = os.path.join(sub, "effect.py")
        if not os.path.exists(effect_py):
            continue
        module_name = f"_plugin_{name}"
        try:
            spec = importlib.util.spec_from_file_location(module_name, effect_py)
            if spec and spec.loader:
                module = importlib.util.module_from_spec(spec)
                # Ensure module is importable by name if needed
                import sys as _sys
                _sys.modules[module_name] = module
                spec.loader.exec_module(module)
                if hasattr(module, "create_effect"):
                    eff = module.create_effect()
                    if isinstance(eff, Effect):
                        effects.append(eff)
        except Exception as e:
            print(f"Failed to load plugin from {effect_py}: {e}")
    return effects


def load_effect_factories(plugins_dir: str) -> List[Tuple[str, Callable[[], Effect]]]:
    """Return (effect_name, factory) pairs for building the Add Effect menu."""
    factories: List[Tuple[str, Callable[[], Effect]]] = []
    if not os.path.isdir(plugins_dir):
        return factories

    for name in os.listdir(plugins_dir):
        sub = os.path.join(plugins_dir, name)
        if not os.path.isdir(sub):
            continue
        effect_py = os.path.join(sub, "effect.py")
        if not os.path.exists(effect_py):
            continue
        module_name = f"_plugin_{name}"
        try:
            spec = importlib.util.spec_from_file_location(module_name, effect_py)
            if spec and spec.loader:
                module = importlib.util.module_from_spec(spec)
                import sys as _sys
                _sys.modules[module_name] = module
                spec.loader.exec_module(module)
                if hasattr(module, "create_effect"):
                    # Instantiate once to get the display name
                    try:
                        eff = module.create_effect()
                        disp_name = eff.name() if isinstance(eff, Effect) else name.title()
                    except Exception:
                        disp_name = name.title()
                    factories.append((disp_name, getattr(module, "create_effect")))
        except Exception as e:
            print(f"Failed to load plugin from {effect_py}: {e}")
    return factories
