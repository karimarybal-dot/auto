from pathlib import Path
import zipfile, subprocess, os, tempfile
with tempfile.TemporaryDirectory() as d:
    app=Path(d)/'app.zip'
    with zipfile.ZipFile(app,'w',zipfile.ZIP_DEFLATED) as z:
        for name in 'app.py core.py directory.py dolphin.py estimate.cjs filters.py forms.py photo.py probe.cjs ui.py live.py vk.cjs names.cjs contact.cjs screening.py phone_api.py photo_deepface.py'.split():
            z.write(name)
    compiler=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    subprocess.run([compiler,'/nologo','/target:winexe','/platform:x64','/out:ParticipantLab-Duo.exe','/r:System.IO.Compression.dll','/r:System.IO.Compression.FileSystem.dll','/r:System.Windows.Forms.dll',f'/resource:{app},app.zip','Update.cs'],check=True)
    assert app.read_bytes() in Path('ParticipantLab-Duo.exe').read_bytes()
