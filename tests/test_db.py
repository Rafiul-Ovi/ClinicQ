def test_execute_and_query_roundtrip(db):
    db.execute("CREATE TABLE t(id INTEGER PRIMARY KEY, v TEXT)")
    db.execute("INSERT INTO t(v) VALUES (?)", ("a",))
    db.execute("INSERT INTO t(v) VALUES (?)", ("b",))
    assert db.query_all("SELECT v FROM t ORDER BY id") == [{"v": "a"}, {"v": "b"}]
    assert db.query_one("SELECT v FROM t WHERE id=?", (2,)) == {"v": "b"}


def test_query_one_returns_none_when_missing(db):
    db.execute("CREATE TABLE t(id INTEGER PRIMARY KEY)")
    assert db.query_one("SELECT * FROM t WHERE id=99") is None
