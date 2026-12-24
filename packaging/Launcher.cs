using System;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.IO.MemoryMappedFiles;
using System.Security.Cryptography;
using System.Threading;
using System.Diagnostics;
using System.Windows.Forms;
using System.Reflection;

[assembly:AssemblyTitle("Anime Cut VN")]
[assembly:AssemblyProduct("Anime Cut VN")]
[assembly:AssemblyVersion("1.0.0.0")]
[assembly:AssemblyFileVersion("1.0.0.0")]

namespace AnimeCut {
    static class Launcher {
        const string Sha="__SHA256__";
        const string AppName="Anime Cut VN";
        static Label status;
        static ProgressBar bar;
        static Form splash;
        static bool testing;
        static void SetProgress(string label, int percent) {
            if (testing) return;
            if (label != status.Text) status.Text=label;
            bar.Value=Math.Min(100, percent);
            Application.DoEvents();
        }
        static void ShowSplash() {
            if (testing) return;
            splash = new Form {
                Text=AppName, StartPosition=FormStartPosition.CenterScreen,
                FormBorderStyle=FormBorderStyle.FixedDialog, ControlBox=false,
                BackColor=Color.FromArgb(22,26,33), ForeColor=Color.White,
                ClientSize=new Size(490,173), Font=new Font("Segoe UI",10),
                Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath)
            };
            splash.Controls.Add(new Label {Left=26,Top=19,Width=440,Height=44,
                Font=new Font("Segoe UI",20,FontStyle.Bold),
                ForeColor=Color.FromArgb(176,238,209), Text=AppName});
            status=new Label{Left=29,Top=79,Width=430,Height=28};
            bar=new ProgressBar{Left=30,Top=123,Width=426,Height=12};
            splash.Controls.Add(status);splash.Controls.Add(bar);
            splash.Show();
        }
        static void Extract(string target) {
            ShowSplash();
            string dir=target+"-"+Guid.NewGuid().ToString("N")+".tmp";
            Directory.CreateDirectory(dir);
            try {
                SetProgress("Đang kiểm tra gói ứng dụng…",2);
                using(var stream=File.OpenRead(Application.ExecutablePath)) {
                    stream.Position=stream.Length-8;
                    long length=new BinaryReader(stream).ReadInt64();
                    long offset=stream.Length-8-length;
                    if(length<1 || offset<1)throw new InvalidDataException("Tệp tải về chưa đầy đủ.");
                    using(var mm=MemoryMappedFile.CreateFromFile(stream,null,0,MemoryMappedFileAccess.Read,HandleInheritability.None,true))
                    using(var view=mm.CreateViewStream(offset,length,MemoryMappedFileAccess.Read)) {
                        using(var sha=SHA256.Create()) {
                            string digest=BitConverter.ToString(sha.ComputeHash(view)).Replace("-","").ToLowerInvariant();
                            if(digest!=Sha)throw new InvalidDataException("Tệp ứng dụng bị lỗi. Vui lòng tải lại.");
                        }
                        view.Position=0;
                        SetProgress("Chuẩn bị mô hình và công cụ dựng phim…",12);
                        using(var zip=new ZipArchive(view,ZipArchiveMode.Read,true)) {
                            long total=0,done=0;
                            foreach(var e in zip.Entries)total+=e.Length;
                            var buffer=new byte[1024*1024];
                            string prefix=Path.GetFullPath(dir)+Path.DirectorySeparatorChar;
                            foreach(var e in zip.Entries) {
                                string path=Path.GetFullPath(Path.Combine(dir,e.FullName));
                                if(!path.StartsWith(prefix,StringComparison.OrdinalIgnoreCase) || e.FullName.Contains(":"))
                                    throw new InvalidDataException("Thư mục không hợp lệ.");
                                Directory.CreateDirectory(Path.GetDirectoryName(path));
                                using(var from=e.Open())
                                using(var to=new FileStream(path,FileMode.CreateNew,FileAccess.Write,FileShare.None)) {
                                    int n;
                                    while((n=from.Read(buffer,0,buffer.Length))>0){
                                        to.Write(buffer,0,n);
                                        done+=n;
                                        SetProgress("Chuẩn bị ứng dụng lần đầu · "+(done*100/total)+"%",12+(int)(done*86/total));
                                    }
                                }
                            }
                        }
                    }
                }
                if(!File.Exists(Path.Combine(dir,"AnimeCutVN.exe")))throw new InvalidDataException("Thiếu tệp thực thi.");
                File.WriteAllText(Path.Combine(dir,"ready.txt"),Sha);
                Directory.Move(dir,target);
                SetProgress("Đang mở phòng dựng…",100);
            } finally {
                if(Directory.Exists(dir))Directory.Delete(dir,true);
            }
        }
        [STAThread]
        static int Main(string[] args){
            Application.EnableVisualStyles();
            testing=args.Length==1 && args[0]=="--no-open";
            try {
                string home=Path.Combine(Environment.GetEnvironmentVariable("LOCALAPPDATA"),"Programs","AnimeCutVN");
                string dest=Path.Combine(home,"1.0.0-"+Sha.Substring(0,12));
                string binary=Path.Combine(dest,"AnimeCutVN.exe");
                string ready=Path.Combine(dest,"ready.txt");
                using(var gate=new Mutex(false,@"Local\AnimeCutVN-"+Sha.Substring(0,16))) {
                    try { if(!gate.WaitOne(180000))throw new TimeoutException("Một phiên khác đang chuẩn bị ứng dụng."); }
                    catch(AbandonedMutexException){}
                    try {
                        if(!File.Exists(binary)||!File.Exists(ready)||File.ReadAllText(ready)!=Sha){
                            if(Directory.Exists(dest))Directory.Move(dest,dest+".old-"+Guid.NewGuid().ToString("N"));
                            Extract(dest);
                        }
                    } finally { gate.ReleaseMutex(); }
                }
                Process.Start(new ProcessStartInfo(binary,testing?"--no-open":"") {
                    WorkingDirectory=dest,UseShellExecute=false,CreateNoWindow=true
                });
                return 0;
            } catch(Exception ex) {
                if(testing)File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("LOCALAPPDATA"),"launch-error.txt"),ex.ToString());
                else MessageBox.Show(ex.Message,AppName,MessageBoxButtons.OK,MessageBoxIcon.Error);
                return 1;
            } finally { if(splash!=null)splash.Dispose(); }
        }
    }
}
