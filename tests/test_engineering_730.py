import unittest,tempfile
from pathlib import Path
from unittest.mock import patch
from nexus.engineering import check_project
class EngineeringTests(unittest.TestCase):
    def test_missing_docker(self):
        with patch('nexus.engineering.shutil.which',return_value=None):
            with self.assertRaises(RuntimeError): check_project('.', 'Python')
    def test_unknown_profile(self):
        with self.assertRaises(ValueError): check_project('.', 'shell')
    def test_isolation(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d,'test_x.py').write_text('import unittest\n')
            with patch('nexus.engineering.shutil.which',return_value='docker'),patch('nexus.engineering.subprocess.run') as run:
                run.return_value.returncode=0
                check_project(d,'Python')
                args=run.call_args_list[0].args[0]
                self.assertIn('--network=none',args); self.assertIn('--read-only',args); self.assertIn('--pull=never',args); self.assertIn('--cap-drop=ALL',args)
                self.assertEqual(run.call_args_list[-1].args[0][1:3],['rm','-f'])
    def test_csharp_profile(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d,'App.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"/>')
            with patch('nexus.engineering.shutil.which',return_value='docker'),patch('nexus.engineering.subprocess.run') as run:
                run.return_value.returncode=0
                check_project(d,'C#'); args=run.call_args_list[0].args[0]
                self.assertIn('mcr.microsoft.com/dotnet/sdk:8.0',args); self.assertIn('App.csproj',args); self.assertIn('--network=none',args)
