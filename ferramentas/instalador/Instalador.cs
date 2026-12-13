// Instalador do OpenFriM para Windows (um .exe pequeno, na raiz da página do projeto: docs/OpenFriM-Instalador.exe).
// Baixa o OpenFriM do último release do GitHub (confere o SHA-256 publicado junto) e o OpenSees 3.8.0 do site oficial
// da UC Berkeley (SHA-256 fixo abaixo), instala na pasta do usuário (sem administrador) e cria os atalhos.
// O OpenSees NÃO é redistribuído aqui: vem de opensees.berkeley.edu, com a licença mostrada antes.
// Opções: /atualizar (chamado pelo programa: espera ele fechar, troca os arquivos e abre de novo),
//         /silencioso (sem janela; aceita a licença por linha de comando), /semopensees, /desinstalar.
// Compilar: python -P ferramentas/gerar_instalador.py  (C# 5, csc do .NET Framework que já vem no Windows).
using System;
using System.ComponentModel;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Net;
using System.Reflection;
using System.Security.Cryptography;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

[assembly: AssemblyTitle("Instalador do OpenFriM")]
[assembly: AssemblyProduct("OpenFriM")]
[assembly: AssemblyVersion("1.0.0.0")]

static class Cfg
{
    public const string Repo = "https://github.com/matheusmerlim1/OpenFriM";
    public const string UrlApp = Repo + "/releases/latest/download/OpenFriM-windows.zip";
    public const string UrlOps = "https://opensees.berkeley.edu/OpenSees/code/OpenSees3.8.0-x64.exe.zip";
    public const string ShaOps = "5e37a5a95c645e31c7700ce6ec5b08c178baedc83241f7cbe10ef10cf6a4fb41";
    public const string Chave = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\OpenFriM";
    // a variável LOCALAPPDATA é a mesma que o OpenFriM usa para achar o OpenSees (nucleo/opensees.py)
    public static string Local = Environment.GetEnvironmentVariable("LOCALAPPDATA")
        ?? Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
    public static string Programas = Path.Combine(Local, "Programs");
    public static string Destino = Path.Combine(Programas, "OpenFriM");
    public static string Exe = Path.Combine(Destino, "OpenFriM.exe");
    public static string PastaOps = Path.Combine(Programas, "OpenSees3.8.0");
    public static string ExeOps = Path.Combine(PastaOps, "bin", "OpenSees.exe");
    public static string Copia = Path.Combine(Local, "OpenFriM", "OpenFriM-Instalador.exe");
    public static string AtalhoMenu = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs), "OpenFriM.lnk");
    public static string AtalhoMesa = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory), "OpenFriM.lnk");
}

class Instalacao
{
    readonly Action<string, int> avisar;          // (texto, % ou -1)
    public Instalacao(Action<string, int> a) { avisar = a; }

    void Baixar(string url, string arq, string nome)
    {
        var req = (HttpWebRequest)WebRequest.Create(url);
        req.UserAgent = "OpenFriM-Instalador";
        req.ReadWriteTimeout = 60000;
        using (var r = req.GetResponse())
        using (var e = r.GetResponseStream())
        using (var s = File.Create(arq))
        {
            long total = r.ContentLength, feito = 0;
            var buf = new byte[1 << 17];
            int n, ult = -1;
            while ((n = e.Read(buf, 0, buf.Length)) > 0)
            {
                s.Write(buf, 0, n);
                feito += n;
                int p = total > 0 ? (int)(100 * feito / total) : -1;
                if (p != ult) { ult = p; avisar("Baixando " + nome + ": " + feito / 1048576 + (total > 0 ? " de " + total / 1048576 : "") + " MB", p); }
            }
            if (total > 0 && feito != total) throw new IOException("download de " + nome + " interrompido");
        }
    }

    static string Sha(string arq)
    {
        using (var h = SHA256.Create())
        using (var f = File.OpenRead(arq))
            return BitConverter.ToString(h.ComputeHash(f)).Replace("-", "").ToLowerInvariant();
    }

    static void Conferir(string arq, string esperado, string nome)
    {
        if (Sha(arq) != esperado)
            throw new InvalidDataException("o arquivo baixado de " + nome + " não confere com o publicado (SHA-256). Nada foi instalado; tente de novo.");
    }

    static void Apagar(string pasta)
    {
        if (Directory.Exists(pasta)) Directory.Delete(pasta, true);
    }

    // extrai ao lado e troca por renomeação: se algo falhar no meio, a versão anterior continua inteira
    static void Trocar(string zip, string raizNoZip, string destino)
    {
        string novo = destino + ".novo", velho = destino + ".velho";
        Apagar(novo);
        Apagar(velho);
        ZipFile.ExtractToDirectory(zip, novo);
        string origem = Path.Combine(novo, raizNoZip);
        if (!Directory.Exists(origem)) throw new InvalidDataException("pacote sem a pasta " + raizNoZip);
        if (Directory.Exists(destino)) Directory.Move(destino, velho);
        try { Directory.Move(origem, destino); }
        catch { if (Directory.Exists(velho)) Directory.Move(velho, destino); throw; }
        try { Apagar(novo); Apagar(velho); } catch (IOException) { } catch (UnauthorizedAccessException) { }
    }

    public static bool Aberto()
    {
        if (!File.Exists(Cfg.Exe)) return false;
        try { using (File.Open(Cfg.Exe, FileMode.Open, FileAccess.ReadWrite, FileShare.None)) return false; }
        catch (IOException) { return true; }
        catch (UnauthorizedAccessException) { return true; }
    }

    public void Instalar(bool comOps, bool esperar)
    {
        if (esperar)
            for (int k = 0; k < 120 && Aberto(); k++) { avisar("Esperando o OpenFriM fechar…", -1); Thread.Sleep(500); }
        if (Aberto()) throw new IOException("o OpenFriM está aberto. Feche o programa e tente de novo.");
        string tmp = Path.Combine(Path.GetTempPath(), "OpenFriM-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(tmp);
        Directory.CreateDirectory(Cfg.Programas);
        try
        {
            string zip = Path.Combine(tmp, "app.zip"), sha = Path.Combine(tmp, "app.sha256");
            Baixar(Cfg.UrlApp + ".sha256", sha, "a conferência");
            Baixar(Cfg.UrlApp, zip, "o OpenFriM");
            avisar("Conferindo o OpenFriM…", -1);
            Conferir(zip, File.ReadAllText(sha).Trim().Split(' ')[0].ToLowerInvariant(), "OpenFriM");
            string ops = Path.Combine(tmp, "ops.zip");
            bool baixarOps = comOps && !File.Exists(Cfg.ExeOps);
            if (baixarOps)
            {
                Baixar(Cfg.UrlOps, ops, "o OpenSees (site oficial)");
                avisar("Conferindo o OpenSees…", -1);
                Conferir(ops, Cfg.ShaOps, "OpenSees");
            }
            avisar("Instalando o OpenFriM…", -1);
            Trocar(zip, "OpenFriM", Cfg.Destino);
            if (baixarOps)
            {
                avisar("Instalando o OpenSees…", -1);
                Trocar(ops, "OpenSees3.8.0", Cfg.PastaOps);
            }
            if (comOps) RuntimeVC();
            Registrar();
        }
        finally { try { Apagar(tmp); } catch (IOException) { } }
        avisar("Pronto.", 100);
    }

    // o OpenSees.exe precisa do runtime do Visual C++; o pacote oficial traz o instalador da Microsoft
    void RuntimeVC()
    {
        string sis = Environment.SystemDirectory, vc = Path.Combine(Cfg.PastaOps, "bin", "vc_redist.x64.exe");
        bool tem = new[] { "vcruntime140.dll", "vcruntime140_1.dll", "msvcp140.dll" }.All(d => File.Exists(Path.Combine(sis, d)));
        if (tem || !File.Exists(vc)) return;
        avisar("Instalando o runtime do Visual C++ (o Windows vai pedir permissão)…", -1);
        try { using (var p = Process.Start(vc, "/install /passive /norestart")) p.WaitForExit(); }
        catch (Win32Exception) { }                  // permissão negada: o OpenFriM abre e usa o solver interno
    }

    static void Atalho(string arq)
    {
        dynamic sh = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic a = sh.CreateShortcut(arq);
        a.TargetPath = Cfg.Exe;
        a.WorkingDirectory = Cfg.Destino;
        a.Description = "OpenFriM: estruturas de aço com o OpenSees";
        a.Save();
    }

    static void Registrar()
    {
        string eu = Assembly.GetExecutingAssembly().Location;
        Directory.CreateDirectory(Path.GetDirectoryName(Cfg.Copia));
        if (!string.Equals(eu, Cfg.Copia, StringComparison.OrdinalIgnoreCase)) File.Copy(eu, Cfg.Copia, true);
        Atalho(Cfg.AtalhoMenu);
        Atalho(Cfg.AtalhoMesa);
        using (var k = Registry.CurrentUser.CreateSubKey(Cfg.Chave))
        {
            k.SetValue("DisplayName", "OpenFriM");
            k.SetValue("DisplayIcon", Cfg.Exe);
            k.SetValue("Publisher", "Matheus Pinheiro Raposo");
            k.SetValue("URLInfoAbout", "https://matheusmerlim1.github.io/OpenFriM/");
            k.SetValue("InstallLocation", Cfg.Destino);
            k.SetValue("UninstallString", "\"" + Cfg.Copia + "\" /desinstalar");
            k.SetValue("NoModify", 1);
            k.SetValue("NoRepair", 1);
        }
    }

    // só o programa, os atalhos e o registro: modelos, configurações e o OpenSees (que serve a outros) ficam
    public static void Desinstalar()
    {
        if (Aberto()) throw new IOException("o OpenFriM está aberto. Feche o programa e tente de novo.");
        Apagar(Cfg.Destino);
        foreach (var a in new[] { Cfg.AtalhoMenu, Cfg.AtalhoMesa }) if (File.Exists(a)) File.Delete(a);
        Registry.CurrentUser.DeleteSubKeyTree(Cfg.Chave, false);
    }
}

class Janela : Form
{
    readonly CheckBox cbOps = new CheckBox(), cbLic = new CheckBox();
    readonly Button bt = new Button(), btFechar = new Button();
    readonly ProgressBar barra = new ProgressBar();
    readonly Label estado = new Label();
    readonly bool atualizar;
    bool instalando, pronto;

    public Janela(bool atualizar)
    {
        this.atualizar = atualizar;
        Text = atualizar ? "Atualizar o OpenFriM" : "Instalar o OpenFriM";
        Icon = Icon.ExtractAssociatedIcon(Assembly.GetExecutingAssembly().Location);
        Font = new Font("Segoe UI", 9.5f);
        AutoScaleMode = AutoScaleMode.Dpi;
        ClientSize = new Size(600, 470);
        FormBorderStyle = FormBorderStyle.FixedDialog;
        MaximizeBox = false;
        StartPosition = FormStartPosition.CenterScreen;
        var t = new Label { Text = Text, Font = new Font("Segoe UI", 16f, FontStyle.Bold), Location = new Point(20, 14), AutoSize = true };
        var s = new Label
        {
            Text = "Instala na sua pasta de usuário, sem pedir administrador, e cria os atalhos.\nPasta: " + Cfg.Destino,
            Location = new Point(22, 54), Size = new Size(556, 42)
        };
        cbOps.Text = "Instalar também o OpenSees 3.8.0 (baixado agora do site oficial, 36 MB)";
        cbOps.SetBounds(22, 102, 556, 26);
        cbOps.Checked = true;
        var lic = new TextBox { Multiline = true, ReadOnly = true, ScrollBars = ScrollBars.Vertical, Text = Licenca(), AccessibleName = "Licença do OpenSees" };
        lic.SetBounds(22, 134, 556, 170);
        cbLic.Text = "Li e aceito a licença do OpenSees (ensino, pesquisa e uso interno)";
        cbLic.SetBounds(22, 310, 556, 26);
        estado.SetBounds(22, 346, 556, 40);
        barra.SetBounds(22, 390, 556, 16);
        bt.Text = atualizar ? "Atualizar" : "Instalar";
        bt.SetBounds(368, 422, 100, 32);
        btFechar.Text = "Cancelar";
        btFechar.SetBounds(478, 422, 100, 32);
        Controls.AddRange(new Control[] { t, s, cbOps, lic, cbLic, estado, barra, bt, btFechar });
        AcceptButton = bt;
        if (File.Exists(Cfg.ExeOps))
        {
            cbOps.Text = "O OpenSees 3.8.0 já está instalado";
            cbOps.Enabled = false;
            cbLic.Checked = true;
            cbLic.Enabled = false;
        }
        EventHandler liga = delegate { cbLic.Visible = lic.Visible = cbOps.Checked; bt.Enabled = !cbOps.Checked || cbLic.Checked; };
        cbOps.CheckedChanged += liga;
        cbLic.CheckedChanged += liga;
        liga(null, null);
        bt.Click += delegate { if (pronto) Abrir(); else Iniciar(); };
        btFechar.Click += delegate { Close(); };
        FormClosing += (o, e) => { if (instalando) e.Cancel = true; };
        Shown += delegate { lic.Select(0, 0); (cbLic.Enabled ? (Control)cbLic : bt).Focus(); };
        if (atualizar && bt.Enabled) Shown += delegate { Iniciar(); };
    }

    public static string Licenca()
    {
        using (var r = new StreamReader(Assembly.GetExecutingAssembly().GetManifestResourceStream("licenca.txt")))
            return r.ReadToEnd().Replace("\r\n", "\n").Replace("\n", "\r\n");
    }

    void Abrir()
    {
        Process.Start(new ProcessStartInfo(Cfg.Exe) { WorkingDirectory = Cfg.Destino });
        Close();
    }

    void Iniciar()
    {
        instalando = true;
        bt.Enabled = btFechar.Enabled = cbOps.Enabled = cbLic.Enabled = false;
        bool ops = cbOps.Checked;
        var w = new BackgroundWorker { WorkerReportsProgress = true };
        w.DoWork += delegate { new Instalacao((txt, p) => w.ReportProgress(Math.Max(p, 0), Tuple.Create(txt, p))).Instalar(ops, atualizar); };
        w.ProgressChanged += (o, e) =>
        {
            var x = (Tuple<string, int>)e.UserState;
            estado.Text = x.Item1;
            barra.Style = x.Item2 < 0 ? ProgressBarStyle.Marquee : ProgressBarStyle.Continuous;
            if (x.Item2 >= 0) barra.Value = Math.Min(x.Item2, 100);
        };
        w.RunWorkerCompleted += (o, e) =>
        {
            instalando = false;
            btFechar.Enabled = bt.Enabled = true;
            btFechar.Text = "Fechar";
            barra.Style = ProgressBarStyle.Continuous;
            if (e.Error != null)
            {
                barra.Value = 0;
                estado.Text = "Não deu certo: " + e.Error.Message;
                bt.Text = "Tentar de novo";
                return;
            }
            pronto = true;
            estado.Text = "OpenFriM instalado." + (File.Exists(Cfg.ExeOps) ? " O OpenSees já vem configurado." : " Sem o OpenSees, o programa usa o solver interno.");
            bt.Text = "Abrir";
            if (atualizar) Abrir();
        };
        w.RunWorkerAsync();
    }
}

static class Programa
{
    [STAThread]
    static int Main(string[] args)
    {
        ServicePointManager.SecurityProtocol |= SecurityProtocolType.Tls12;
        Func<string, bool> tem = o => args.Contains(o, StringComparer.OrdinalIgnoreCase);
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        if (tem("/silencioso"))
        {
            try
            {
                if (tem("/desinstalar")) Instalacao.Desinstalar();
                else new Instalacao(delegate { }).Instalar(!tem("/semopensees"), tem("/atualizar"));
                return 0;
            }
            catch (Exception e)
            {
                File.WriteAllText(Path.Combine(Path.GetTempPath(), "OpenFriM-Instalador.log"), e.ToString());
                return 1;
            }
        }
        if (tem("/desinstalar"))
        {
            if (MessageBox.Show("Remover o OpenFriM deste computador?\n\nSeus modelos, as configurações e o OpenSees ficam.", "OpenFriM",
                                MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes) return 0;
            try { Instalacao.Desinstalar(); MessageBox.Show("OpenFriM removido.", "OpenFriM"); return 0; }
            catch (Exception e) { MessageBox.Show(e.Message, "OpenFriM", MessageBoxButtons.OK, MessageBoxIcon.Error); return 1; }
        }
        Application.Run(new Janela(tem("/atualizar")));
        return 0;
    }
}
