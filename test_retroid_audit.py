import io, json, os, tempfile, unittest, zlib
from pathlib import Path
from unittest.mock import patch
import identification
import retroid_audit as r

class AuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)/"ROMs"; self.root.mkdir()
        self.out=Path(self.tmp.name)/"output"
    def tearDown(self): self.tmp.cleanup()
    def file(self,name,blob):
        p=self.root/name; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(blob); return p
    def gc(self,name="GameCube/Mario.iso"):
        return self.file(name,b"\x00"*28+bytes.fromhex("c2339f3d")+b"\x00"*20000)
    def psp(self):
        b=bytearray(19*2048); loc=16*2048; b[loc:loc+6]=b"\x01CD001"
        b[loc+156+2:loc+156+6]=(17).to_bytes(4,"little")
        b[loc+156+10:loc+156+14]=(2048).to_bytes(4,"little")
        off=17*2048; b[off]=42; b[off+32]=8; b[off+33:off+41]=b"PSP_GAME"
        return self.file("PSP/Example.iso",b)
    def cue(self):
        self.file("PS1/Example.bin",b"\0"*2352*3)
        return self.file("PS1/Example.cue",b'FILE "Example.bin" BINARY\n TRACK 01 MODE1/2352\n INDEX 01 00:00:00\n')
    def entries(self,**kwargs): return {e.path:e for e in r.scan(self.root,**kwargs)[0]}
    def test_magic(self):
        self.gc(); self.psp()
        self.file("Wii/Incorrect.iso",b"fake")
        e=self.entries()
        self.assertEqual(e[str(Path("GameCube/Mario.iso"))].method,"rvz")
        self.assertEqual(e[str(Path("PSP/Example.iso"))].method,"cso")
        self.assertEqual(e[str(Path("Wii/Incorrect.iso"))].status,"manuel")
    def test_cue(self):
        self.cue(); e=self.entries()
        self.assertEqual(e[str(Path("PS1/Example.cue"))].method,"cd")
        self.assertEqual(e[str(Path("PS1/Example.bin"))].status,"piste")
        self.file("PS1/Collection.m3u",b"Example.cue\n")
        self.assertEqual(self.entries()[str(Path("PS1/Example.cue"))].status,"manuel")
    def test_gdi_eligible(self):
        self.file("Dreamcast/track01.bin",b"x"*2352)
        self.file("Dreamcast/Test.gdi",b"1\n1 0 4 2352 track01.bin 0\n")
        self.assertEqual(self.entries()[str(Path("Dreamcast/Test.gdi"))].method,"gdi")
    def test_signature(self):
        src=self.cue()
        dest=self.file("PS1/Restored.cue",b'FILE "Other.bin" BINARY\n TRACK 01 MODE1/2352\n INDEX 01 00:00:00\n')
        self.assertEqual(r.descriptor_signature(src),r.descriptor_signature(dest))
        dest.write_text('FILE "Other.bin" BINARY\n TRACK 01 MODE1/2352\n INDEX 01 00:02:00\n',encoding="utf-8")
        self.assertNotEqual(r.descriptor_signature(src),r.descriptor_signature(dest))
    def test_manual(self):
        for name in ("Switch/A.nsp","PS3/B.pkg","WiiU/C.wud","Wii/D.wbfs","PS1/E.chd"):
            self.file(name,b"fake")
        self.assertFalse(any(e.method for e in self.entries().values()))
    def test_duplicate(self):
        self.file("GBA/A.gba",b"x"); self.file("GBA/B.gba",b"x")
        self.assertTrue(all("Doublon exact" in e.note for e in self.entries(duplicates=True).values()))
    def test_collision(self):
        self.gc("GameCube/a.iso"); self.gc("GameCube/a.gcm")
        self.assertTrue(all(e.status=="manuel" for e in self.entries().values()))
    def test_disjoint(self):
        with self.assertRaises(ValueError): r.check_roots(self.root,self.root/"out")
    def test_reports(self):
        self.gc(); e,w=r.scan(self.root)
        j,c=r.save_reports(self.out,self.root,e,w)
        self.assertEqual(json.loads(j.read_text(encoding="utf-8"))["summary"]["auto_jobs"],1)
        self.assertIn("rvz",c.read_text(encoding="utf-8-sig"))
    def fake_run(self,cmd,log,stop):
        src=Path(cmd[cmd.index("-i")+1]); dest=Path(cmd[cmd.index("-o")+1])
        if cmd[cmd.index("-f")+1]=="rvz": dest.write_bytes(zlib.compress(src.read_bytes()))
        else: dest.write_bytes(zlib.decompress(src.read_bytes()))
    def test_success_and_no_overwrite(self):
        src=self.gc(); original=src.read_bytes(); e=r.scan(self.root)[0][0]
        with patch.object(r,"check_converter",return_value="fixture"), patch.object(r,"run",side_effect=self.fake_run):
            status,gain,note=r.convert_one(e,self.root,self.out,{"dolphin":"dummy"},lambda:False,io.StringIO())
            self.assertEqual(status,"converti"); self.assertGreater(gain,0)
            target=self.out/"convertis"/e.target
            self.assertEqual(zlib.decompress(target.read_bytes()),original)
            self.assertEqual(r.convert_one(e,self.root,self.out,{"dolphin":"dummy"},lambda:False,io.StringIO())[0],"existe")
            target.write_bytes(zlib.compress(b"another image"))
            with self.assertRaisesRegex(ValueError,"SHA-256"):
                r.convert_one(e,self.root,self.out,{"dolphin":"dummy"},lambda:False,io.StringIO())
            self.assertEqual(zlib.decompress(target.read_bytes()),b"another image")
            self.assert_clean()
        self.assertEqual(src.read_bytes(),original)
    def assert_clean(self):
        for prefix in (".retroid-*",".rp6-work-*"):
            self.assertFalse(list(self.out.rglob(prefix)))

    def test_cancel_during_conversion(self):
        src=self.gc()
        e=r.scan(self.root)[0][0]
        def abort(cmd,log,stop):
            target=Path(cmd[cmd.index("-o")+1])
            target.write_bytes(b"unfinished")
            self.assertNotIn("convertis",target.parts)
            raise InterruptedError()
        with patch.object(r,"check_converter",return_value="fixture"), patch.object(r,"run",side_effect=abort):
            row,=r.execute(self.root,self.out,[e],{"dolphin":"dummy"},say=lambda _:None)
        self.assertEqual(row[2],"annule")
        self.assertFalse((self.out/"convertis"/e.target).exists())
        self.assertTrue(src.exists())
        self.assert_clean()

    def test_work_files_are_never_games(self):
        for folder in (".retroid-legacy", ".rp6-work-old"):
            self.gc("GameCube/"+folder+"/restored.iso")
        self.file("GameCube/.rp6-legacy.part",b"incomplete")
        entries, warnings = r.scan(self.root)
        self.assertFalse(entries)
        self.assertEqual(len(warnings),3)

    def test_refuse_racing_destination(self):
        self.gc()
        entry=r.scan(self.root)[0][0]
        other=self.file("other",b"own")
        dest=self.out/"convertis"/entry.target
        dest.parent.mkdir(parents=True)
        dest.write_bytes(b"new")
        with self.assertRaisesRegex(ValueError,"entre-temps"):
            r.publish(entry,other,dest,"verified",lambda:False)
        self.assertEqual(dest.read_bytes(),b"new")

    def test_mismatch_unpublished(self):
        src=self.gc(); original=src.read_bytes(); e=r.scan(self.root)[0][0]
        def bad(cmd,log,stop):
            self.fake_run(cmd,log,stop)
            if cmd[-1]=="iso": Path(cmd[cmd.index("-o")+1]).write_bytes(b"broken")
        with patch.object(r,"check_converter",return_value="fixture"), patch.object(r,"run",side_effect=bad):
            with self.assertRaisesRegex(ValueError,"SHA-256"): r.convert_one(e,self.root,self.out,{"dolphin":"dummy"},lambda:False,io.StringIO())
        self.assertFalse((self.out/"convertis"/e.target).exists())
        self.assertEqual(src.read_bytes(),original)
    def test_cd_metadata_rejection(self):
        src=self.cue(); e=next(x for x in r.scan(self.root)[0] if x.method)
        def fake(cmd,log,stop):
            if cmd[1]=="createcd": Path(cmd[cmd.index("-o")+1]).write_bytes(b"CHD")
            if cmd[1]=="extractcd":
                desc=Path(cmd[cmd.index("-o")+1]); track=desc.parent/"restore.bin"
                track.write_bytes((src.parent/"Example.bin").read_bytes())
                desc.write_text('FILE "restore.bin" BINARY\n TRACK 01 MODE1/2352\n INDEX 01 00:02:00\n',encoding="utf-8")
        with patch.object(r,"check_converter",return_value="fixture"), patch.object(r,"run",side_effect=fake):
            with self.assertRaisesRegex(ValueError,"Structure"): r.convert_one(e,self.root,self.out,{"chdman":"dummy"},lambda:False,io.StringIO())
        self.assertFalse((self.out/"convertis"/e.target).exists())
    def test_gdi_roundtrip(self):
        track=self.file("Dreamcast/track01.bin",b"x"*2352)
        self.file("Dreamcast/Test.gdi",b"1\n1 0 4 2352 track01.bin 0\n")
        e=next(x for x in r.scan(self.root)[0] if x.method)
        def fake(cmd,log,stop):
            if cmd[1]=="createcd": Path(cmd[cmd.index("-o")+1]).write_bytes(b"CHD")
            if cmd[1]=="extractcd":
                desc=Path(cmd[cmd.index("-o")+1])
                (desc.parent/"out01.bin").write_bytes(track.read_bytes())
                desc.write_text("1\n1 0 4 2352 out01.bin 0\n",encoding="utf-8")
        with patch.object(r,"check_converter",return_value="fixture"), patch.object(r,"run",side_effect=fake):
            self.assertEqual(r.convert_one(e,self.root,self.out,{"chdman":"dummy"},lambda:False,io.StringIO())[0],"converti")
    @unittest.skipUnless(os.environ.get("CHDMAN_TEST"), "Set CHDMAN_TEST to the real chdman executable")
    def test_chdman_split_tracks(self):
        tracks = [("MODE1/2352", b"\0"), ("AUDIO", b"\x05")]
        lines = []
        for number, (kind, byte) in enumerate(tracks, 1):
            name = f"Track {number}.bin"
            self.file("PS1/" + name, byte * (2352 * 300))
            lines.append(f'FILE "{name}" BINARY\n  TRACK {number:02} {kind}\n    INDEX 01 00:00:00\n')
        cue = self.file("PS1/Two files.cue", "".join(lines).encode())
        entry = self.entries()[str(cue.relative_to(self.root))]
        self.assertEqual(len(entry.refs), 2)
        paths = [cue, *(self.root / name for name in entry.refs)]
        before = [r.sha([p]) for p in paths]
        try:
            rows = r.execute(self.root, self.out, [entry], {"chdman": os.environ["CHDMAN_TEST"]})
        finally:
            for log in self.out.glob("conversion-*.log"):
                print(log.read_text(encoding="utf-8", errors="replace"))
        self.assertEqual(rows[0][2], "converti", rows)
        self.assertEqual(before, [r.sha([p]) for p in paths])
        dest = self.out / "convertis" / entry.target
        expected = r.sha([dest])
        self.assertEqual(r.transfer_digest(dest), expected)
        print("Verified CUE geometry and both restored track SHA-256 values", before[1:])

        # A change in the second BIN must invalidate the pair even when the
        # descriptor, first track, output, sizes and timestamps stay identical.
        audio = paths[2]
        stamp = audio.stat()
        with audio.open("r+b") as stream:
            stream.seek(stamp.st_size // 2)
            stream.write(b"\x06")
        os.utime(audio, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
        self.assertEqual(before[:2], [r.sha([p]) for p in paths[:2]])
        self.assertNotEqual(before[2], r.sha([audio]))
        self.assertEqual(expected, r.sha([dest]))
        self.assertFalse(identification.receipt(self.out, dest))
        with self.assertRaises(ValueError):
            r.transfer_digest(dest)

    def assert_receipted_mismatch(self, entry, tools):
        dest = self.out / "convertis" / entry.target
        # Refuse before even probing the executable, including a second retry
        # after the original receipt has been withdrawn.
        with patch.object(r.subprocess, "Popen", side_effect=AssertionError("unexpected command")) as spawn:
            for _ in range(2):
                row, = r.execute(self.root, self.out, [entry], tools, limit=1)
                spawn.assert_not_called()
                self.assertEqual(row[2], "erreur", row)
                self.assertIn("SHA-256", row[4])
                self.assertFalse(identification.receipt(self.out, dest))
                with self.assertRaises(ValueError):
                    r.transfer_digest(dest)
        self.assert_clean()

    @unittest.skipUnless(os.environ.get("CHDMAN_TEST"), "Real chdman path not provided")
    def test_refuse_existing_corrupt_chd(self):
        cue = self.cue()
        track = cue.with_suffix(".bin")
        track.write_bytes(b"\x07" * (2352 * 300))
        source = r.sha([cue,track])
        e = self.entries()[str(cue.relative_to(self.root))]
        dest = self.out / "convertis" / e.target
        tools = {"chdman": os.environ["CHDMAN_TEST"]}
        def convert(expected, out):
            logs = set(out.glob("conversion-*.log"))
            row, = r.execute(self.root,out,[e],tools,limit=1)
            log, = set(out.glob("conversion-*.log")) - logs
            content = log.read_text(encoding="utf-8",errors="replace")
            print(content)
            self.assertIn(" verify ",content)
            if expected != "converti": self.assertNotIn(" createcd ",content)
            self.assertEqual(row[2],expected,row)
            if expected == "existe": self.assertEqual(row[3],0)
            self.assert_clean()
            return row
        convert("converti", self.out)
        valid = dest.read_bytes()
        convert("existe", self.out)
        self.assertEqual(dest.read_bytes(),valid)
        self.assertEqual(r.transfer_digest(dest), r.sha([dest]))
        # Flip a header byte, preserving size and modification time.
        stamp = dest.stat()
        broken = bytes([valid[0]^1]) + valid[1:]
        dest.write_bytes(broken)
        os.utime(dest,ns=(stamp.st_atime_ns,stamp.st_mtime_ns))
        print("Existing CHD header corrupted, length unchanged",len(broken))
        self.assert_receipted_mismatch(e, tools)
        self.assertEqual(dest.read_bytes(),broken)
        # Without a known digest, the real verifier must still inspect the CHD.
        legacy = self.out / "legacy"
        old_dest = legacy / "convertis" / e.target
        old_dest.parent.mkdir(parents=True)
        old_dest.write_bytes(broken)
        self.assertIn("Réutilisation refusée", convert("erreur", legacy)[4])
        self.assertEqual(old_dest.read_bytes(), broken)
        with self.assertRaises(ValueError):
            r.transfer_digest(old_dest)
        self.assertEqual(r.sha([cue,track]),source)
        print("Refused corrupted CHD. No overwrite, source unchanged, no temporary residue.")

    @unittest.skipUnless(os.environ.get("CHDMAN_OLD_TEST"), "Set CHDMAN_OLD_TEST to chdman 0.264")
    def test_chdman_too_old(self):
        cue = self.cue()
        entry = self.entries()[str(cue.relative_to(self.root))]
        row, = r.execute(self.root, self.out, [entry], {"chdman": os.environ["CHDMAN_OLD_TEST"]})
        self.assertEqual(row[2], "erreur")
        self.assertIn("chdman 0.264", row[4])
        self.assertIn("0.265", row[4])
        self.assertFalse((self.out / "convertis").exists())

    def test_version_probe(self):
        from translate_conversion import translate
        with patch.object(r.subprocess, "run") as process:
            process.return_value.returncode = 1
            process.return_value.stdout = b"maxcso v1.13.0\r\n"
            self.assertEqual(r.check_converter("maxcso", "tool", io.StringIO()), "1.13.0")
            for banner in (b"maxcso v1.9.9", b"", b"not maxcso v2.0.0"):
                process.return_value.stdout = banner
                with self.assertRaises(ValueError) as err:
                    r.check_converter("maxcso", "tool", io.StringIO())
                self.assertIn("Minimum required version is 1.13.0", translate(str(err.exception)))
            process.side_effect = r.subprocess.TimeoutExpired("probe", 10)
            with self.assertRaisesRegex(r.ConverterTimeout, "10 s"):
                r.check_converter("chdman", "tool", io.StringIO())

    def test_unrecognized_build(self):
        path = self.file("wrong.exe", b"unknown")
        for key in r.PINNED_TOOLS:
            with self.assertRaisesRegex(ValueError, "empreinte inconnue"):
                r.check_converter(key, path, io.StringIO())

    @unittest.skipUnless(os.environ.get("DOLPHIN_TEST"), "Real tool bundle not configured")
    def test_converter_builds(self):
        import sys
        for key in ("dolphin", "maxcso", "zarchive"):
            with self.subTest(key=key):
                r.check_converter(key, os.environ[key.upper() + "_TEST"], sys.stdout)

    def check_real_iso(self, src, key, var, method):
        original = r.sha([src])
        e = self.entries()[str(src.relative_to(self.root))]
        self.assertEqual(e.method, method)
        log_path = self.out.parent / "conversion.log"
        try:
            with log_path.open("w", encoding="utf-8") as log:
                status, gain, note = r.convert_one(e, self.root, self.out, {key: os.environ[var]}, lambda: False, log)
        finally:
            print(log_path.read_text(encoding="utf-8", errors="replace"))
        self.assertEqual(status, "converti", note)
        self.assertGreater(gain, 0)
        self.assertEqual(original, r.sha([src]))
        converted = self.out / "convertis" / e.target
        print(key, note, "source SHA-256", original, "output SHA-256", r.sha([converted]))
        with log_path.open("w",encoding="utf-8") as log:
            row = r.convert_one(e,self.root,self.out,{key: os.environ[var]},lambda:False,log)
        self.assertEqual(row[:2],("existe",0))
        self.assert_clean()

    @unittest.skipUnless(os.environ.get("DOLPHIN_TEST"), "Real DolphinTool path not provided")
    def test_real_rvz(self):
        image = bytearray(2 * 1024 * 1024)
        image[:6] = b"GTEST1"
        image[28:32] = bytes.fromhex("c2339f3d")
        image[-16:] = bytes(range(16))
        src = self.file("GameCube/Test image.iso", image)
        self.check_real_iso(src, "dolphin", "DOLPHIN_TEST", "rvz")

    @unittest.skipUnless(os.environ.get("MAXCSO_TEST"), "Real maxcso path not provided")
    def test_real_cso(self):
        src = self.psp()
        with src.open("ab") as f:
            f.write(bytes(range(256)) * 1024)
        self.check_real_iso(src, "maxcso", "MAXCSO_TEST", "cso")

        # Starting with a real CSO, make only the block-size field invalid.
        e=self.entries()[str(src.relative_to(self.root))]
        dest=self.out/"convertis"/e.target
        self.assertEqual(r.transfer_digest(dest), r.sha([dest]))
        stamp=dest.stat()
        with dest.open("r+b") as f:
            f.seek(16)
            f.write((128).to_bytes(4,"little"))
        os.utime(dest,ns=(stamp.st_atime_ns,stamp.st_mtime_ns))
        digest=r.sha([dest])
        tools={"maxcso": os.environ["MAXCSO_TEST"]}
        self.assert_receipted_mismatch(e, tools)
        # An older copy without a receipt still gets the header check.
        legacy=self.out/"legacy"
        old_dest=legacy/"convertis"/e.target
        old_dest.parent.mkdir(parents=True)
        old_dest.write_bytes(dest.read_bytes())
        row,=r.execute(self.root,legacy,[e],tools,limit=1)
        self.assertEqual(row[2],"erreur")
        self.assertIn("En-tête CSO",row[4])
        self.assertEqual(digest,r.sha([dest]))
        self.assertEqual(digest,r.sha([old_dest]))
        with self.assertRaises(ValueError):
            r.transfer_digest(old_dest)
        for log in legacy.glob("conversion-*.log"):
            self.assertNotIn("--decompress",log.read_text(encoding="utf-8"))
        self.assert_clean()

    @unittest.skipUnless(os.environ.get("CHDMAN_TEST"), "Real chdman path not provided")
    def test_real_dvd(self):
        # Exercise the DVD command with an aligned small fixture, bypassing only
        # the 900 MiB eligibility threshold. This does not claim PS2 recognition.
        src = self.file("PS2/Test.iso", bytes(range(256)) * 8192)
        original = r.sha([src])
        e = r.Entry("PS2/Test.iso", "ps2", src.stat().st_size, "auto", "ps2dvd", target="PS2/Test.chd")
        self.check_real_chd(e)
        self.assertEqual(original, r.sha([src]))

    @unittest.skipUnless(os.environ.get("CHDMAN_TEST"), "Real chdman path not provided")
    def test_real_single_bin(self):
        cue = self.cue()
        cue.with_suffix(".bin").write_bytes(b"\0" * (2352 * 300))
        self.check_real_chd(self.entries()[str(cue.relative_to(self.root))])

    @unittest.skipUnless(os.environ.get("CHDMAN_TEST"), "Real chdman path not provided")
    def test_real_gdi(self):
        tracks = ("1 0 4 2352 track01.bin 0", "2 300 0 2352 track02.raw 0",
                  "3 45000 4 2352 track03.bin 0")
        for i, line in enumerate(tracks, 1):
            self.file("Dreamcast/" + line.split()[4], bytes([i]) * (2352 * 300))
        gdi = self.file("Dreamcast/Test.gdi", ("3\n" + "\n".join(tracks) + "\n").encode())
        self.check_real_chd(self.entries()[str(gdi.relative_to(self.root))])

    def check_real_chd(self, e):
        try:
            row, = r.execute(self.root, self.out, [e], {"chdman": os.environ["CHDMAN_TEST"]})
        finally:
            for log in self.out.glob("conversion-*.log"):
                print(log.read_text(encoding="utf-8", errors="replace"))
        self.assertEqual(row[2], "converti", row)
        print(e.method, "CHD SHA-256", r.sha([self.out / "convertis" / e.target]))

    def test_tool_missing(self):
        self.gc(); e=r.scan(self.root)[0][0]
        self.assertEqual(r.convert_one(e,self.root,self.out,{},lambda:False,io.StringIO())[0],"outil absent")
    def test_symlink(self):
        self.gc()
        try: (self.root/"link.iso").symlink_to(self.root/"GameCube/Mario.iso")
        except OSError: self.skipTest("Création de liens non autorisée")
        self.assertEqual(len(r.scan(self.root)[0]),1)

if __name__=="__main__": unittest.main(verbosity=2)
