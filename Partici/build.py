from pathlib import Path
import io,zipfile,re,sys,subprocess,tempfile,os
root=Path(__file__).resolve().parent
b=Path(sys.argv[1]).read_bytes()
compiler=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
with tempfile.TemporaryDirectory() as tmp:
    runtime=Path(tmp)/'runtime.zip'
    app=Path(tmp)/'app.zip'
    for m in re.finditer(rb'PK\x05\x06',b):
        end=m.end()+18
        try:z=zipfile.ZipFile(io.BytesIO(b[:end]))
        except zipfile.BadZipFile:continue
        if 'pythonw.exe' in z.namelist():
            if z.testzip():raise ValueError('Bad runtime')
            runtime.write_bytes(b[min(x.header_offset for x in z.infolist()):end])
            break
    if not runtime.exists():raise ValueError('Runtime missing')
    with zipfile.ZipFile(app,'w',zipfile.ZIP_DEFLATED) as z:
        for name in 'app.py core.py directory.py dolphin.py estimate.cjs filters.py forms.py photo.py probe.cjs ui.py live.py vk.cjs names.cjs contact.cjs screening.py phone_api.py photo_deepface.py'.split():
            z.write(root/name,name)
    subprocess.run([compiler,'/nologo','/target:winexe','/platform:x64','/out:ParticipantLab-Duo.exe','/r:System.IO.Compression.dll','/r:System.IO.Compression.FileSystem.dll','/r:System.Windows.Forms.dll',f'/resource:{runtime},runtime.zip',f'/resource:{app},app.zip',root/'Launcher.cs'],check=True)
