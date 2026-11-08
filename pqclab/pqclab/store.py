import json
import sqlite3
import time
from pathlib import Path

SCHEMA = """
create table if not exists events(id integer primary key, ts real, cycle int, agent text, kind text, data text);
create table if not exists configs(id integer primary key, ts real, cycle int, agent text, config text, total real, result text);
create table if not exists findings(id integer primary key, ts real, cycle int, topic text, title text, summary text, impact text, sources text);
create table if not exists playbooks(id integer primary key, ts real, agent text, version int, rules text, reward real, note text);
create table if not exists rewards(id integer primary key, ts real, cycle int, agent text, reward real, detail text);
create table if not exists patches(id integer primary key, ts real, cycle int, title text, rationale text, diff text, status text, test_output text);
create table if not exists experiments(id integer primary key, ts real, cycle int, title text, hypothesis text, configs text, results text, conclusion text);
"""


class Store:
    def __init__(self, path="pqclab_data/pqclab.db"):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def _ins(self, table, **kw):
        kw["ts"] = time.time()
        for k, v in kw.items():
            if isinstance(v, (dict, list)):
                kw[k] = json.dumps(v, default=str)
        cols = ",".join(kw)
        cur = self.db.execute(f"insert into {table}({cols}) values({','.join('?' * len(kw))})", list(kw.values()))
        self.db.commit()
        return cur.lastrowid

    def _rows(self, sql, args=()):
        out = []
        for r in self.db.execute(sql, args).fetchall():
            d = dict(r)
            for k, v in d.items():
                if isinstance(v, str) and v[:1] in "[{":
                    try:
                        d[k] = json.loads(v)
                    except json.JSONDecodeError:
                        pass
            out.append(d)
        return out

    def event(self, cycle, agent, kind, data):
        return self._ins("events", cycle=cycle, agent=agent, kind=kind, data=data)

    def add_config(self, cycle, agent, config, result):
        return self._ins("configs", cycle=cycle, agent=agent, config=config, total=result.get("total", -1), result=result)

    def best_configs(self, k=5):
        return self._rows("select id,cycle,agent,config,total,result from configs order by total desc limit ?", (k,))

    def best_total(self):
        r = self.db.execute("select max(total) from configs").fetchone()[0]
        return r if r is not None else 0.0

    def add_finding(self, cycle, f):
        dup = self.db.execute("select id from findings where lower(title)=lower(?)", (f.get("title", ""),)).fetchone()
        if dup:
            return None
        return self._ins("findings", cycle=cycle, topic=f.get("topic", ""), title=f.get("title", ""), summary=f.get("summary", ""), impact=f.get("impact", ""), sources=f.get("sources", []))

    def findings(self, k=20, query=None):
        if query:
            q = f"%{query.lower()}%"
            return self._rows("select * from findings where lower(title||summary||topic) like ? order by id desc limit ?", (q, k))
        return self._rows("select * from findings order by id desc limit ?", (k,))

    def playbook(self, agent, version=None):
        if version is None:
            r = self._rows("select * from playbooks where agent=? order by version desc limit 1", (agent,))
        else:
            r = self._rows("select * from playbooks where agent=? and version=?", (agent, version))
        return r[0] if r else {"agent": agent, "version": 0, "rules": [], "reward": None}

    def playbook_history(self, agent):
        return self._rows("select version,reward,note,rules from playbooks where agent=? order by version", (agent,))

    def save_playbook(self, agent, rules, reward, note=""):
        v = self.playbook(agent)["version"] + 1
        self._ins("playbooks", agent=agent, version=v, rules=rules, reward=reward, note=note)
        return v

    def set_playbook_reward(self, agent, version, reward):
        self.db.execute("update playbooks set reward=? where agent=? and version=?", (reward, agent, version))
        self.db.commit()

    def best_playbook(self, agent):
        r = self._rows("select * from playbooks where agent=? and reward is not null order by reward desc, version desc limit 1", (agent,))
        return r[0] if r else None

    def add_reward(self, cycle, agent, reward, detail):
        return self._ins("rewards", cycle=cycle, agent=agent, reward=reward, detail=detail)

    def rewards(self, agent, k=10):
        return self._rows("select cycle,reward,detail from rewards where agent=? order by id desc limit ?", (agent, k))

    def add_patch(self, cycle, title, rationale, diff):
        return self._ins("patches", cycle=cycle, title=title, rationale=rationale, diff=diff, status="staged", test_output="")

    def patch(self, pid):
        r = self._rows("select * from patches where id=?", (pid,))
        return r[0] if r else None

    def patches(self, status=None):
        if status:
            return self._rows("select id,cycle,title,status from patches where status=? order by id", (status,))
        return self._rows("select id,cycle,title,status from patches order by id")

    def update_patch(self, pid, status, test_output=None):
        if test_output is None:
            self.db.execute("update patches set status=? where id=?", (status, pid))
        else:
            self.db.execute("update patches set status=?, test_output=? where id=?", (status, test_output, pid))
        self.db.commit()

    def add_experiment(self, cycle, e):
        return self._ins("experiments", cycle=cycle, title=e.get("title", ""), hypothesis=e.get("hypothesis", ""), configs=e.get("configs", []), results=e.get("results", []), conclusion=e.get("conclusion", ""))

    def experiments(self, k=10):
        return self._rows("select * from experiments order by id desc limit ?", (k,))

    def events(self, k=50, agent=None):
        if agent:
            return self._rows("select * from events where agent=? order by id desc limit ?", (agent, k))
        return self._rows("select * from events order by id desc limit ?", (k,))

    def last_cycle(self):
        r = self.db.execute("select max(cycle) from events").fetchone()[0]
        return r or 0
