import re


def validate(instance, schema, root=None):
    root = root or schema
    errors = []
    _v(instance, schema, "$", root, errors)
    return errors


def _resolve(ref, root):
    parts = ref[2:].split("/")
    cur = root
    for part in parts:
        cur = cur[part]
    return cur


def _type_ok(value, type_name):
    if type_name == "string":
        return isinstance(value, str)
    if type_name == "boolean":
        return isinstance(value, bool)
    if type_name == "null":
        return value is None
    if type_name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if type_name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if type_name == "object":
        return isinstance(value, dict)
    if type_name == "array":
        return isinstance(value, list)
    return True


def _v(inst, sch, path, root, errors):
    if "$ref" in sch:
        _v(inst, _resolve(sch["$ref"], root), path, root, errors)
        return
    if "const" in sch and inst != sch["const"]:
        errors.append(f"{path} != const {sch['const']}")
    if "enum" in sch and inst not in sch["enum"]:
        errors.append(f"{path} 不在枚举 {sch['enum']} 中")
    type_name = sch.get("type")
    if type_name and not _type_ok(inst, type_name):
        errors.append(f"{path} 类型应为 {type_name}")
        return

    if isinstance(inst, dict):
        if "required" in sch:
            for key in sch["required"]:
                if key not in inst:
                    errors.append(f"{path} 缺少必填字段 {key}")
        if sch.get("additionalProperties") is False:
            allowed = set(sch.get("properties", {}))
            for key in inst:
                if key not in allowed:
                    errors.append(f"{path} 出现未允许字段 {key}")
        for key, sub in (sch.get("properties") or {}).items():
            if key in inst:
                _v(inst[key], sub, f"{path}.{key}", root, errors)

    if isinstance(inst, list):
        if "minItems" in sch and len(inst) < sch["minItems"]:
            errors.append(f"{path} 少于 {sch['minItems']} 项")
        if "items" in sch:
            for i, item in enumerate(inst):
                _v(item, sch["items"], f"{path}[{i}]", root, errors)

    if isinstance(inst, str):
        if "minLength" in sch and len(inst) < sch["minLength"]:
            errors.append(f"{path} 长度小于 {sch['minLength']}")
        if sch.get("format") == "date-time" and not re.match(r"^\d{4}-\d{2}-\d{2}T", inst):
            errors.append(f"{path} 不是合法的 date-time")
    if isinstance(inst, (int, float)) and not isinstance(inst, bool):
        if "minimum" in sch and inst < sch["minimum"]:
            errors.append(f"{path} 小于最小值 {sch['minimum']}")
        if "maximum" in sch and inst > sch["maximum"]:
            errors.append(f"{path} 大于最大值 {sch['maximum']}")
