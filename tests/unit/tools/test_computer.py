import pytest

from griptape.artifacts import ErrorArtifact
from griptape.tools import ComputerTool
from tests.mocks.docker.fake_api_client import make_fake_client


class TestComputer:
    @pytest.fixture()
    def computer(self):
        return ComputerTool(docker_client=make_fake_client())

    def test_execute_code(self, computer):
        assert computer.execute_code({"values": {"code": "print(1)", "filename": "foo.py"}}).value == "hello world"

    def test_execute_command(self, computer):
        assert computer.execute_command({"values": {"command": "ls"}}).value == "hello world"

    @pytest.mark.parametrize("filename", ["foo.py", "./foo.py", "sub/../foo.py", "..foo.py", "sub/foo.py"])
    def test_execute_code_writes_inside_local_workdir(self, tmp_path, filename):
        workdir = tmp_path / "workdir"
        (workdir / "sub").mkdir(parents=True)
        computer = ComputerTool(docker_client=make_fake_client(), local_workdir=str(workdir))

        result = computer.execute_code({"values": {"code": "print(1)", "filename": filename}})

        assert result.value == "hello world"
        assert (workdir / filename).read_text() == "print(1)"

    @pytest.mark.parametrize("filename", ["../escaped.py", "sub/../../escaped.py", "{tmp_path}/escaped.py"])
    def test_execute_code_rejects_filename_outside_local_workdir(self, tmp_path, filename):
        workdir = tmp_path / "workdir"
        (workdir / "sub").mkdir(parents=True)
        computer = ComputerTool(docker_client=make_fake_client(), local_workdir=str(workdir))

        result = computer.execute_code({"values": {"code": "print(1)", "filename": filename.format(tmp_path=tmp_path)}})

        assert not (tmp_path / "escaped.py").exists()
        assert isinstance(result, ErrorArtifact)

    @pytest.mark.parametrize("filename", ["link.py", "linked/target.py"])
    def test_execute_code_rejects_symlink_out_of_local_workdir(self, tmp_path, filename):
        workdir = tmp_path / "workdir"
        workdir.mkdir()
        target = tmp_path / "target.py"
        target.write_text("original")
        # The workdir is mounted read-write, so code in the container can leave a link behind.
        (workdir / "link.py").symlink_to(target)
        (workdir / "linked").symlink_to(tmp_path, target_is_directory=True)
        computer = ComputerTool(docker_client=make_fake_client(), local_workdir=str(workdir))

        result = computer.execute_code({"values": {"code": "print(1)", "filename": filename}})

        assert target.read_text() == "original"
        assert isinstance(result, ErrorArtifact)

    def test_execute_code_works_with_symlinked_local_workdir(self, tmp_path):
        workdir = tmp_path / "workdir"
        workdir.mkdir()
        link = tmp_path / "link"
        link.symlink_to(workdir, target_is_directory=True)
        computer = ComputerTool(docker_client=make_fake_client(), local_workdir=str(link))

        result = computer.execute_code({"values": {"code": "print(1)", "filename": "foo.py"}})

        assert result.value == "hello world"
        assert (workdir / "foo.py").read_text() == "print(1)"

    @pytest.mark.parametrize("filename", ["foo.py", "missing/../foo.py", "{workdir}/foo.py"])
    def test_execute_code_runs_the_written_file(self, tmp_path, mocker, filename):
        computer = ComputerTool(docker_client=make_fake_client(), local_workdir=str(tmp_path))
        execute_command = mocker.spy(ComputerTool, "execute_command_in_container")

        computer.execute_code({"values": {"code": "print(1)", "filename": filename.format(workdir=tmp_path)}})

        assert (tmp_path / "foo.py").read_text() == "print(1)"
        assert execute_command.call_args.args[1] == "python /griptape/foo.py"
