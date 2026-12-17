"""Fast row lookups for the audit loops.

The audit checks every employee and system one by one. Filtering a whole
table for each one (events[events["employee_id"] == ...]) gets very slow
with thousands of rows, because every filter scans the full table again.

group_rows() splits a table once; rows_for() then finds the matching rows
directly. The rows returned are the same rows, in the same order, as the
boolean filter they replace.
"""


def group_rows(dataframe, columns):
    """Split a table once into {(value, ...): matching rows}."""
    if dataframe.empty:
        return {}

    return {
        key if isinstance(key, tuple) else (key,): rows
        for key, rows in dataframe.groupby(list(columns), sort=False, dropna=True)
    }


def rows_for(groups, dataframe, *key):
    """Rows whose columns equal `key`, or an empty table with the same columns."""
    rows = groups.get(tuple(key))
    return rows if rows is not None else dataframe.iloc[0:0]


def parse_each_utc(series):
    """Parse each distinct timestamp text once, as UTC.

    The audit loops used to parse the same timestamps again for every
    employee. Parsing every distinct value on its own gives the same result
    as parsing it inside the loop, just once instead of many times.
    """
    import pandas as pd

    parsed = {
        value: pd.to_datetime(value, errors="coerce", utc=True)
        for value in pd.unique(series.dropna())
    }
    return pd.to_datetime(series.map(parsed), errors="coerce", utc=True)