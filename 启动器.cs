using System;
using System.IO;
using System.Diagnostics;
using System.Windows.Forms;
[assembly: System.Reflection.AssemblyTitle("原神周记")]
[assembly: System.Reflection.AssemblyProduct("原神周记")]
class Start {
 [STAThread] static void Main(string[] args) {
  string folder=AppDomain.CurrentDomain.BaseDirectory;
  string program=Path.Combine(folder,"main.pyw");
  string python=@"G:\anaconda\pythonw.exe";
  try {
   if(!File.Exists(program)||!File.Exists(python)) throw new FileNotFoundException("请保留程序文件夹和 G:\\anaconda 环境。");
   bool check=Array.IndexOf(args,"--check")>=0;
   var p = new ProcessStartInfo(python, "-E -s \""+program+"\"" + (check?" --check":Array.IndexOf(args,"--quiet")>=0?" --quiet":""));
   p.WorkingDirectory=folder; p.UseShellExecute=false; p.CreateNoWindow=true;
   p.EnvironmentVariables["PATH"]=@"G:\anaconda;G:\anaconda\Library\bin;G:\anaconda\DLLs;"+Environment.GetEnvironmentVariable("PATH");
   var child=Process.Start(p); if(check) { if(!child.WaitForExit(12000)) Environment.Exit(2); Environment.Exit(child.ExitCode); }
  } catch(Exception e){if(Array.IndexOf(args,"--check")>=0) Environment.Exit(3);MessageBox.Show(e.Message,"原神周记");}
 }
}
