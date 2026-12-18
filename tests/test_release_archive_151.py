import pytest
from nexus.release_archive import archive, inventory

def test_archive(tmp_path):
    src=tmp_path/'trusted.exe'; src.write_bytes(b'example')
    dest=archive(tmp_path,src)
    assert archive(tmp_path,src)==dest
    assert 'SHA-256 OK' in inventory(tmp_path)
    (dest/'setup.exe').write_bytes(b'changed')
    assert 'ПОВРЕЖДЁН' in inventory(tmp_path)
    with pytest.raises(ValueError): archive(tmp_path,src)

def test_invalid(tmp_path):
    with pytest.raises(ValueError): archive(tmp_path,tmp_path/'missing.exe')
