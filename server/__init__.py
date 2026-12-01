"""Reconstruct an editable Wiki using the existing authenticated Files connection."""

def read_native_project(db, names, item, ordinal):
    model, = db.execute('SELECT webos_wiki.open_native(%s,%s,%s)', (names, item, ordinal)).fetchone()
    return model
