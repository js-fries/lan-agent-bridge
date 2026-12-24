import json, os, socket, sqlite3, subprocess, sys, tempfile, time, unittest
from pathlib import Path
S = str(Path(__file__).with_name("cc_bridge.py"))
IP, PORT = os.environ.get("CCB_TEST_IP", "127.0.0.1"), "18977"
NW = 0x08000000


class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = Path(tempfile.mkdtemp())
        cls.hub = None
        assert cls.run_("a", "init", "--host", IP, "--port", PORT, "--name", "alice").returncode == 0
        cls.start()
        r = cls.run_("a", "invite", "--name", "bob")
        cls.inv = json.loads(r.stdout)
        cls.j = ["join", "--host", IP, "--port", PORT, "--fp", cls.inv["fp"], "--code", cls.inv["code"]]
        cls.bad_fp = cls.run_("c", "join", "--host", IP, "--port", PORT, "--fp", "0" * 64, "--code", cls.inv["code"])
        cls.first = cls.run_("b", *cls.j)
        cls.reuse = cls.run_("d", *cls.j)

    @classmethod
    def env(cls, who, **k):
        return dict(os.environ, CCB_HOME=str(cls.t / who), **k)

    @classmethod
    def run_(cls, who, *a, **k):
        return subprocess.run([sys.executable, S, *a], env=cls.env(who, **k), capture_output=True, encoding="utf-8", timeout=60, creationflags=NW)

    @classmethod
    def start(cls):
        cls.hub = subprocess.Popen([sys.executable, S, "serve"], env=cls.env("a", CCB_RATE="40"), creationflags=NW)
        for _ in range(50):
            try:
                socket.create_connection((IP, int(PORT)), 1).close(); return
            except OSError:
                time.sleep(.1)
        raise RuntimeError("hub")

    @classmethod
    def tearDownClass(cls):
        cls.hub.kill(); cls.hub.wait()

    def bg(self, who):
        return subprocess.Popen([sys.executable, S, "wait"], env=self.env(who), stdout=subprocess.PIPE, encoding="utf-8", creationflags=NW)

    def test_1_join_gates(self):
        self.assertEqual(self.first.returncode, 0, self.first.stdout + self.first.stderr)
        for who in "ab":
            acl = subprocess.run(["icacls", str(self.t / who / "config.json")], capture_output=True, text=True, errors="replace", creationflags=NW).stdout
            self.assertEqual(acl.count("(F)"), 2, acl); self.assertEqual(acl.count(":("), 2, acl)
        self.assertEqual(self.bad_fp.returncode, 4); self.assertIn("指紋不符", self.bad_fp.stdout)
        self.assertEqual(self.reuse.returncode, 4); self.assertIn("邀請碼無效", self.reuse.stdout)

    def test_2_live_both_ways_and_attachment(self):
        w = self.bg("b"); time.sleep(2)
        f = self.t / "x.log"; f.write_bytes(bytes(range(256)) * 4000)
        r = self.run_("a", "send", "哈囉 繁中", "--file", str(f))
        self.assertIn("對方正在等候", r.stdout)
        out = w.communicate(timeout=10)[0]
        self.assertIn("哈囉 繁中", out); self.assertIn("來自 alice", out)
        got = [l[3:] for l in out.splitlines() if l.startswith("附件：")][0]
        self.assertEqual(Path(got).read_bytes(), f.read_bytes())
        self.assertEqual(self.run_("b", "send", "回覆").returncode, 0)
        self.assertIn("來自 bob", self.run_("a", "wait").stdout)

    def test_3_offline_queue_survives_hub_restart_no_dup(self):
        time.sleep(36)
        self.assertIn("已排隊", self.run_("b", "send", "Q1").stdout)
        self.hub.kill(); self.hub.wait(); type(self).start()
        self.assertIn("Q1", self.run_("a", "wait").stdout)
        w = self.bg("a"); time.sleep(3); self.assertIsNone(w.poll())
        self.assertEqual(sqlite3.connect(self.t / "a/hub.db").execute("select count(*) from msg where body like '%Q1%'").fetchone()[0], 0)
        w2 = self.bg("a"); self.assertIn("已接手", w.communicate(timeout=10)[0])
        w2.kill(); w2.communicate()

    def test_4_crash_before_print_is_redelivered(self):
        self.run_("b", "send", "C1"); self.assertIn("C1", self.run_("a", "wait").stdout)
        m = max((self.t / "a/inbox").glob("*/read"), key=lambda p: p.stat().st_mtime); m.unlink()
        self.assertIn("C1", self.run_("a", "wait").stdout)

    def test_5_bad_token_and_ip(self):
        p = self.t / "b/config.json"; old = p.read_text("utf-8")
        p.write_text(json.dumps(dict(json.loads(old), token="x")), "utf-8")
        self.assertEqual(self.run_("b", "send", "no").returncode, 4); p.write_text(old, "utf-8")
        c = sqlite3.connect(self.t / "a/hub.db")
        c.execute("update party set ip='203.0.113.9'"); c.commit()
        self.assertEqual(self.run_("b", "status").returncode, 0)
        self.assertEqual(c.execute("select ip from party where name='bob'").fetchone()[0], IP)
        n = c.execute("select body from msg where src='system' and dst='alice'").fetchall()
        self.assertTrue(any("bob 的連線位址由 203.0.113.9" in r[0] for r in n), n); c.close()
        w = self.bg("a"); time.sleep(4); self.assertIsNone(w.poll()); w.kill(); w.communicate()
        self.assertIn("連線位址", self.run_("a", "read").stdout)

    def test_5a_kinds_wake_and_round_limit(self):
        sid = lambda r: r.stdout.split()[1]
        w = self.bg("b"); time.sleep(2)
        r = self.run_("a", "send", "N1", "--kind", "通知"); self.assertIn("不喚醒", r.stdout)
        time.sleep(3); self.assertIsNone(w.poll())
        q = self.run_("a", "send", "Q9", "--kind", "提問", "--speaker", "Agent·CC")
        out = w.communicate(timeout=10)[0]
        self.assertIn("N1", out); self.assertIn("【alice｜Agent·CC】提問", out)
        w = self.bg("a"); time.sleep(2)
        r = self.run_("b", "send", "A9", "--kind", "回報", "--re", sid(q)[:8]); self.assertNotIn("不喚醒", r.stdout)
        self.assertIn("A9", w.communicate(timeout=10)[0])
        self.assertIn("不喚醒", self.run_("b", "send", "A9b", "--kind", "回報", "--re", sid(q)).stdout)
        for i in range(2):
            self.assertNotIn("主動停止", self.run_("a", "send", "again", "--re", sid(q)).stdout)
        s = self.run_("a", "send", "STOPPED", "--re", sid(q)); self.assertIn("主動停止", s.stdout); self.assertEqual(s.returncode, 0)
        self.assertNotIn("主動停止", self.run_("a", "send", "go", "--re", sid(q), "--continue").stdout)
        w = self.bg("b"); w.communicate(timeout=15)
        self.run_("b", "send", "B-OUT", "--kind", "通知")
        wall = self.run_("b", "watch", "--once").stdout
        for t in ("N1", "A9", "B-OUT", "送出", "收到"):
            self.assertIn(t, wall)
        self.assertIn("主動停止", self.run_("a", "watch", "--once").stdout)

    def test_5b_daily_cap(self):
        p = self.t / "a/config.json"; old = p.read_text("utf-8")
        p.write_text(json.dumps(dict(json.loads(old), daily_wake=0)), "utf-8")
        self.assertIn("今日已被喚醒", self.run_("b", "send", "cap").stdout); p.write_text(old, "utf-8")
        w = self.bg("a"); time.sleep(4); self.assertIsNone(w.poll()); w.kill(); w.communicate()
        self.assertIn("cap", self.run_("a", "read").stdout)

    def test_5c_units(self):
        sys.path.insert(0, str(Path(S).parent)); import cc_bridge as m
        for ip, ok in (("10.1.2.3", 1), ("172.31.0.1", 1), ("192.168.9.9", 1), ("172.32.0.1", 0), ("8.8.8.8", 0), ("169.254.1.1", 0), ("127.0.0.1", 0)):
            self.assertEqual(bool(m.lan_block(ip)), bool(ok), ip)
        self.assertEqual(m.clean("a" + chr(27) + "[31mb" + chr(0x202e) + "c"), "a[31mbc")
        real = m.own_ip("10.255.255.254"); self.assertNotEqual(real, "10.255.255.254")
        if real:
            self.assertEqual(m.own_ip(real), real)

    def test_5d_old_client_and_rename(self):
        old = os.environ.get("CCB_OLD")
        if not old:
            self.skipTest("CCB_OLD 未設，未測舊版相容")
        env = self.env("b")
        run = lambda *a: subprocess.run([sys.executable, old, *a], env=env, capture_output=True, encoding="utf-8", timeout=60, creationflags=NW)
        self.run_("b", "read")
        while sqlite3.connect(self.t / "a/hub.db").execute("select count(*) from msg where dst='bob' and acked is null").fetchone()[0]:
            run("wait")
        r = run("send", "OLD"); self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertIn("OLD", self.run_("a", "wait").stdout)
        self.run_("a", "send", "TOOLD", "--kind", "通知"); self.assertIn("TOOLD", run("wait").stdout)
        self.assertIn("已改名", self.run_("a", "rename", "--name", "bob", "--to", "Bobby").stdout)
        self.assertIn("Bobby", self.run_("b", "status").stdout)
        self.run_("a", "rename", "--name", "Bobby", "--to", "bob")

    def test_5e_host_ip_change(self):
        if IP.startswith("127."):
            self.skipTest("需 CCB_TEST_IP=實體內網 IP")
        self.assertEqual(self.run_("b", "status").returncode, 0)
        pa, pb = self.t / "a/config.json", self.t / "b/config.json"
        self.assertTrue(json.loads(pb.read_text("utf-8")).get("hostname"))
        self.hub.kill(); self.hub.wait()
        for p in (pa, pb):
            p.write_text(json.dumps(dict(json.loads(p.read_text("utf-8")), host="10.255.255.254")), "utf-8")
        type(self).start()
        self.assertEqual(json.loads(pa.read_text("utf-8"))["host"], IP)
        self.assertEqual(self.run_("b", "status").returncode, 0)
        self.assertEqual(json.loads(pb.read_text("utf-8"))["host"], IP)

    def test_6_names(self):
        sys.path.insert(0, str(Path(S).parent)); import cc_bridge as m
        self.assertEqual(m.safe_name("..\\..\\a/evil.py"), "evil.py")
        self.assertEqual(m.safe_name("NUL.txt"), "_NUL.txt"); self.assertEqual(m.safe_name(".."), "file")

    def test_7_rate_then_revoke_then_unreachable(self):
        rc = [self.run_("a", "send", "r%d" % i).returncode for i in range(41)]
        self.assertEqual(rc[0], 0); self.assertEqual(rc[-1], 4)
        self.run_("a", "revoke", "--name", "bob")
        self.assertNotEqual(self.run_("b", "send", "x").returncode, 0)
        self.hub.kill(); self.hub.wait()
        self.assertEqual(self.run_("b", "wait", CCB_UNREACHABLE="3").returncode, 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
