from dataclasses import fields


class RecordMixin:
    @classmethod
    def from_row(cls, row):
        if row is None:
            return None
        names = {field.name for field in fields(cls)}
        values = {name: row[name] for name in names if name in row}
        return cls(**values)

    def __getitem__(self, key):
        return getattr(self, key)

    def __setitem__(self, key, value):
        setattr(self, key, value)

    def get(self, key, default=None):
        return getattr(self, key, default)

    def pop(self, key, default=None):
        if not hasattr(self, key):
            return default
        value = getattr(self, key)
        delattr(self, key)
        return value
