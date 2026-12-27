# dictconfig_handler

## Overview

Reads typed values and builds dataclasses from an OmegaConf `DictConfig` or from YAML presets packaged in a library.

## Components

| Component | Description |
|-----------|-------------|
| [handler.py](./handler.py) | `DictConfigHandler`: looks up values by dot-notation key, checks their types, and builds dataclasses from sections. |
| [preset_catalog.py](./preset_catalog.py) | `PresetCatalog`: lists the presets packaged in a library and builds its settings from them or from a user's file. |
| [py.typed](./py.typed) | PEP 561 marker for type checkers. |
