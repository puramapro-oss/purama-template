"""Offline acceptance tests for the public bootstrap command."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


BOOTSTRAP = Path(__file__).resolve().parents[1] / "purama-new.sh"


class BootstrapDeploymentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.trace = self.root / "vercel-calls"
        self.script = self.root / "purama-new.sh"
        shutil.copyfile(BOOTSTRAP, self.script)
        # None of the commands that can publish, install or access a database
        # use the host's implementation, credentials or network.
        for name in ("npm", "git"):
            self.stub(name, "exit 0")
        self.stub("npx", """
test "$1" = 'create-next-app@latest'
case " $* " in *' --disable-git '*) ;; *) exit 64 ;; esac
case " $* " in
    *' --src-dir '*) mkdir -p "$2/src/app" ;;
    *) mkdir -p "$2/app" ;;
esac
""")
        self.stub("psql", 'test "$PGPASSWORD" = "test-db" && test "$FAIL_AT" != "schema"')
        self.stub("gh", 'test "$FAIL_AT" != "github"')
        self.stub("vercel", """
case "$1" in
    link) operation=link ;;
    env)
        operation="env:$3"
        if [ "$3" = SUPABASE_SERVICE_ROLE_KEY ]; then
            cat > "$TEST_ROOT/observed-env-value"
        else
            cat >/dev/null
        fi ;;
    --prod) operation=deploy ;;
    *) exit 64 ;;
esac
printf '%s\\n' "$operation" >> "$TEST_ROOT/vercel-calls"
test "$operation" != "$FAIL_AT"
""")

    def stub(self, name, script):
        path = self.bin / name
        path.write_text("#!/bin/sh\nset -eu\n" + script + "\n")
        path.chmod(0o755)

    def run_bootstrap(self, failure="", github=False):
        result = subprocess.run(
            ["bash", str(self.script), "exemple", "Exemple", "Application de recette"],
            env={
                "PATH": f"{self.bin}:{os.environ['PATH']}",
                "HOME": str(self.root),
                "TEST_ROOT": str(self.root),
                "FAIL_AT": failure,
                "GH_TOKEN": "test-git" if github else "",
                "VERCEL_TOKEN": "test-vercel",
                "SUPABASE_SERVICE_ROLE_KEY": "test-supabase",
                "POSTGRES_PASSWORD": "test-db",
            },
            capture_output=True, text=True, timeout=25,
        )
        self.output = result.stdout + result.stderr
        self.calls = self.trace.read_text().splitlines() if self.trace.exists() else []
        return result.returncode

    def test_link_failure_stops_before_env_and_deploy(self):
        self.assertNotEqual(self.run_bootstrap("link"), 0)
        self.assertEqual(self.calls, ["link"])
        self.assertNotIn("Deploy Vercel OK", self.output)

    def test_env_failure_stops_before_next_variable_and_deploy(self):
        self.assertNotEqual(self.run_bootstrap("env:SUPABASE_SERVICE_ROLE_KEY"), 0)
        self.assertEqual(self.calls[-1], "env:SUPABASE_SERVICE_ROLE_KEY")
        self.assertNotIn("deploy", self.calls)
        self.assertNotIn("test-supabase", self.output)

    def test_deploy_failure_exits_without_success_summary(self):
        self.assertNotEqual(self.run_bootstrap("deploy"), 0)
        self.assertEqual(self.calls[-1], "deploy")
        self.assertNotIn("Deploy Vercel OK", self.output)
        self.assertNotIn("Domaine prévu", self.output)

    def test_completed_scaffold_preserves_value_and_reports_optional_steps(self):
        self.assertEqual(self.run_bootstrap(), 0, self.output)
        self.assertEqual(self.calls.count("deploy"), 1)
        self.assertEqual((self.root / "observed-env-value").read_bytes(), b"test-supabase")
        app = self.root / "exemple"
        self.assertFalse((app / "app").exists())
        self.assertTrue((app / "src/app/page.tsx").is_file())
        css = (app / "src/app/globals.css").read_text()
        self.assertNotIn("APP_COLOR_PLACEHOLDER", css)
        self.assertIn("--primary: #7C3AED", css)
        self.assertIn("https://exemple.purama.dev", self.output)
        self.assertIn("non demandé", self.output)
        self.assertIn("schéma disponible", self.output)
        self.assertNotIn("https://github.com/puramapro-oss/exemple", self.output)

    def test_optional_failures_are_reported(self):
        self.assertEqual(self.run_bootstrap("schema", github=True), 0, self.output)
        self.assertIn("schéma non confirmé", self.output)
        self.assertIn("https://github.com/puramapro-oss/exemple", self.output)

    def test_github_failure_does_not_claim_repository(self):
        self.assertEqual(self.run_bootstrap("github", github=True), 0, self.output)
        self.assertIn("création ou envoi non confirmé", self.output)
        self.assertNotIn("https://github.com/puramapro-oss/exemple", self.output)


if __name__ == "__main__":
    unittest.main()
