// Instalador do OpenFriM para Windows (um .exe pequeno, na raiz da página do projeto: docs/OpenFriM-Instalador.exe).
// Baixa o OpenFriM do último release do GitHub (confere o SHA-256 publicado junto) e o OpenSees 3.8.0 do site oficial
// da UC Berkeley (SHA-256 fixo abaixo), instala na pasta escolhida (padrão: a do usuário, sem administrador) e cria os
// atalhos. Na pasta escolhida só mexe nos itens do programa (Cfg.Itens): arquivo do usuário ali dentro fica.
// O OpenSees NÃO é redistribuído aqui: vem de opensees.berkeley.edu, com a licença mostrada antes.
// Opções: /atualizar (chamado pelo programa: espera ele fechar, troca os arquivos e abre de novo),
//         /silencioso (sem janela; aceita a licença por linha de comando), /pasta:<pasta>, /semopensees,
//         /desinstalar (com /comopensees remove também o OpenSees).
// Compilado com TESTE (gerar_instalador.py --teste=<url>,<pasta>): baixa de <url> e não toca no registro nem nos
// atalhos de verdade.
// Compilar: python -P ferramentas/gerar_instalador.py  (C# 5, csc do .NET Framework que já vem no Windows).
using System;
using System.Collections.Generic;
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
[assembly: AssemblyVersion("1.2.0.0")]

static class Cfg
{
    public const string Repo = "https://github.com/matheusmerlim1/OpenFriM";
#if TESTE
    public const string UrlApp = Teste.Url;
    public const string Chave = @"Software\OpenFriM-teste-instalador";
    static string Pasta(Environment.SpecialFolder p) { string d = Path.Combine(Teste.Pasta, p.ToString()); Directory.CreateDirectory(d); return d; }
#else
    public const string UrlApp = Repo + "/releases/latest/download/OpenFriM-windows.zip";
    public const string Chave = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\OpenFriM";
    static string Pasta(Environment.SpecialFolder p) { return Environment.GetFolderPath(p); }
#endif
    public const string UrlOps = "https://opensees.berkeley.edu/OpenSees/code/OpenSees3.8.0-x64.exe.zip";
    public const string ShaOps = "5e37a5a95c645e31c7700ce6ec5b08c178baedc83241f7cbe10ef10cf6a4fb41";
    // a variável LOCALAPPDATA é a mesma que o OpenFriM usa para achar o OpenSees (nucleo/opensees.py)
    public static string Local = Environment.GetEnvironmentVariable("LOCALAPPDATA")
        ?? Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
    public static string Programas = Path.Combine(Local, "Programs");
    public static string Padrao = Path.Combine(Programas, "OpenFriM");
    public static string Dados = Path.Combine(Local, "OpenFriM");
    public static string Anotacao = Path.Combine(Dados, "pasta.txt");      // onde está instalado (lido por nucleo/atualizacao.py)
    public static string Destino = Instalado() ?? Padrao;
    public static string Exe { get { return Path.Combine(Destino, "OpenFriM.exe"); } }
    // o que é do programa dentro da pasta dele (ferramentas/gerar_exe.py); nada mais é apagado
    public static readonly string[] Itens = { "OpenFriM.exe", "_internal", "versao.json", "OpenFriM-Instalador.exe" };
    public static string PastaOps = Path.Combine(Programas, "OpenSees3.8.0");
    public static string ExeOps = Path.Combine(PastaOps, "bin", "OpenSees.exe");
    public static string Copia = Path.Combine(Dados, "OpenFriM-Instalador.exe");
    public static string AtalhoMenu = Path.Combine(Pasta(Environment.SpecialFolder.Programs), "OpenFriM.lnk");
    public static string AtalhoTirar = Path.Combine(Pasta(Environment.SpecialFolder.Programs), "Desinstalar OpenFriM.lnk");
    public static string AtalhoMesa = Path.Combine(Pasta(Environment.SpecialFolder.DesktopDirectory), "OpenFriM.lnk");

    public static bool EhOpenFriM(string pasta)
    {
        return File.Exists(Path.Combine(pasta, "OpenFriM.exe")) && File.Exists(Path.Combine(pasta, "versao.json"));
    }

    // pasta da instalação atual (null = não instalado); a 0.4.0 não anotava: estava sempre na pasta padrão
    public static string Instalado()
    {
        try
        {
            string p = File.ReadAllText(Anotacao).Trim();
            if (p.Length > 0 && Path.IsPathRooted(p) && EhOpenFriM(p)) return p;
        }
        catch (IOException) { }
        catch (UnauthorizedAccessException) { }
        catch (ArgumentException) { }
        return EhOpenFriM(Padrao) ? Padrao : null;
    }

    // a pasta final sempre termina em OpenFriM: escolher "D:\\Programas" instala em "D:\\Programas\\OpenFriM"
    public static string Normalizar(string p)
    {
        p = Environment.ExpandEnvironmentVariables((p ?? "").Trim().Trim('"'));
        if (p.Length < 3 || !(p[1] == ':' && p[2] == '\\' || p.StartsWith(@"\\")))
            throw new ArgumentException("escreva a pasta completa, por exemplo D:\\Programas.");
        try { p = Path.GetFullPath(p); }
        catch (Exception e) { throw new ArgumentException("essa pasta não é válida: " + e.Message); }
        if (p.Length > 3) p = p.TrimEnd('\\');
        return string.Equals(Path.GetFileName(p), "OpenFriM", StringComparison.OrdinalIgnoreCase) ? p : Path.Combine(p, "OpenFriM");
    }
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

    static void Mover(string de, string para)
    {
        if (Directory.Exists(de)) Directory.Move(de, para); else File.Move(de, para);
    }

    // extrai numa subpasta do destino (mesmo disco) e troca item a item por renomeação: se algo falhar no meio, volta
    // tudo como estava; o que não é do pacote fica na pasta
    static void Trocar(string zip, string raizNoZip, string destino)
    {
        string novo = Path.Combine(destino, ".novo"), velho = Path.Combine(destino, ".velho");
        Directory.CreateDirectory(destino);
        Apagar(novo);
        Apagar(velho);
        var saiu = new List<string>();
        var entrou = new List<string>();
        try
        {
            ZipFile.ExtractToDirectory(zip, novo);
            string origem = Path.Combine(novo, raizNoZip);
            if (!Directory.Exists(origem)) throw new InvalidDataException("pacote sem a pasta " + raizNoZip);
            Directory.CreateDirectory(velho);
            foreach (string item in Directory.GetFileSystemEntries(origem).Select(Path.GetFileName))
            {
                string alvo = Path.Combine(destino, item);
                if (File.Exists(alvo) || Directory.Exists(alvo)) { Mover(alvo, Path.Combine(velho, item)); saiu.Add(item); }
                Mover(Path.Combine(origem, item), alvo);
                entrou.Add(item);
            }
        }
        catch
        {
            foreach (string item in entrou) Mover(Path.Combine(destino, item), Path.Combine(novo, raizNoZip, item));
            foreach (string item in saiu) Mover(Path.Combine(velho, item), Path.Combine(destino, item));
            try { Apagar(novo); Apagar(velho); } catch (IOException) { } catch (UnauthorizedAccessException) { }
            throw;
        }
        try { Apagar(novo); Apagar(velho); } catch (IOException) { } catch (UnauthorizedAccessException) { }
    }

    static bool Vazia(string pasta) { return !Directory.EnumerateFileSystemEntries(pasta).Any(); }

    // confere a pasta escolhida antes de baixar 200 MB
    static void Preparar(string destino)
    {
        if (File.Exists(destino)) throw new IOException("já existe um arquivo com o nome " + destino + ".");
        if (Directory.Exists(destino) && !Vazia(destino) && !Cfg.EhOpenFriM(destino))
            throw new IOException("a pasta " + destino + " já tem outros arquivos. Escolha outra pasta.");
        try
        {
            Directory.CreateDirectory(destino);
            string t = Path.Combine(destino, ".teste-" + Guid.NewGuid().ToString("N"));
            File.WriteAllText(t, "");
            File.Delete(t);
        }
        catch (UnauthorizedAccessException)
        {
            throw new IOException("sem permissão para gravar em " + destino + ". Pastas como Arquivos de Programas pedem administrador; escolha outra.");
        }
        long livre = -1;
        try { livre = new DriveInfo(Path.GetPathRoot(destino)).AvailableFreeSpace; } catch (ArgumentException) { } catch (IOException) { }
        if (livre >= 0 && livre < 800L << 20)
            throw new IOException("falta espaço no disco de " + destino + ": o programa precisa de 800 MB livres.");
    }

    // tira da pasta só o que é do programa; a pasta some se ficar vazia
    static void Remover(string pasta)
    {
        if (!Cfg.EhOpenFriM(pasta)) return;
        foreach (string item in Cfg.Itens.Concat(new[] { ".novo", ".velho" }))
        {
            string p = Path.Combine(pasta, item);
            if (Directory.Exists(p)) Directory.Delete(p, true); else if (File.Exists(p)) File.Delete(p);
        }
        if (Vazia(pasta)) Directory.Delete(pasta);
    }

    public static bool Aberto(string pasta)
    {
        string exe = Path.Combine(pasta, "OpenFriM.exe");
        if (!File.Exists(exe)) return false;
        try { using (File.Open(exe, FileMode.Open, FileAccess.ReadWrite, FileShare.None)) return false; }
        catch (IOException) { return true; }
        catch (UnauthorizedAccessException) { return true; }
    }

    public void Instalar(bool comOps, bool esperar)
    {
        string antes = Cfg.Instalado(), destino = Cfg.Destino;
        if (esperar)
            for (int k = 0; k < 120 && Aberto(destino); k++) { avisar("Esperando o OpenFriM fechar…", -1); Thread.Sleep(500); }
        if (Aberto(destino) || antes != null && Aberto(antes)) throw new IOException("o OpenFriM está aberto. Feche o programa e tente de novo.");
        bool existia = Directory.Exists(destino);
        Preparar(destino);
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
            Trocar(zip, "OpenFriM", destino);
            if (baixarOps)
            {
                avisar("Instalando o OpenSees…", -1);
                Trocar(ops, "OpenSees3.8.0", Cfg.PastaOps);
            }
            if (comOps) RuntimeVC();
            Registrar();
            // mudou de pasta: a instalação antiga sai, sem levar arquivo do usuário que esteja nela
            if (antes != null && !string.Equals(antes, destino, StringComparison.OrdinalIgnoreCase))
                try { Remover(antes); } catch (IOException) { } catch (UnauthorizedAccessException) { }
        }
        catch
        {
            if (!existia && Directory.Exists(destino) && Vazia(destino)) Directory.Delete(destino);
            throw;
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

    static void Atalho(string arq, string alvo, string args, string descricao)
    {
        dynamic sh = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic a = sh.CreateShortcut(arq);
        a.TargetPath = alvo;
        a.Arguments = args;
        a.WorkingDirectory = Path.GetDirectoryName(alvo);
        a.Description = descricao;
        a.Save();
    }

    static void Registrar()
    {
        string eu = Assembly.GetExecutingAssembly().Location;
        Directory.CreateDirectory(Cfg.Dados);
        File.WriteAllText(Cfg.Anotacao, Cfg.Destino);
        if (!string.Equals(eu, Cfg.Copia, StringComparison.OrdinalIgnoreCase)) File.Copy(eu, Cfg.Copia, true);
        Atalho(Cfg.AtalhoMenu, Cfg.Exe, "", "OpenFriM: estruturas de aço com o OpenSees");
        Atalho(Cfg.AtalhoMesa, Cfg.Exe, "", "OpenFriM: estruturas de aço com o OpenSees");
        Atalho(Cfg.AtalhoTirar, Cfg.Copia, "/desinstalar", "Remover o OpenFriM deste computador");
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

    // o programa, os atalhos, o registro do Windows e esta cópia do instalador. Modelos, configurações e arquivos do
    // usuário na pasta ficam; o OpenSees só sai se pedirem (outros programas podem usar)
    public static void Desinstalar(bool comOps)
    {
        string pasta = Cfg.Instalado();
        if (pasta != null && Aberto(pasta)) throw new IOException("o OpenFriM está aberto. Feche o programa e tente de novo.");
        if (comOps) Apagar(Cfg.PastaOps);
        if (pasta != null) Remover(pasta);
        foreach (var a in new[] { Cfg.AtalhoMenu, Cfg.AtalhoMesa, Cfg.AtalhoTirar, Cfg.Anotacao }) if (File.Exists(a)) File.Delete(a);
        Registry.CurrentUser.DeleteSubKeyTree(Cfg.Chave, false);
        ApagarCopia();
    }

    // um .exe aberto não se apaga: um cmd espera este processo sair, apaga a cópia e a pasta dela (se ficou vazia; o
    // registro de erros do programa mora ali)
    static void ApagarCopia()
    {
        if (!File.Exists(Cfg.Copia)) return;
        var i = new ProcessStartInfo(Path.Combine(Environment.SystemDirectory, "cmd.exe"),
            "/d /c \"(for /L %i in (1,1,60) do @if exist \"%OFM_EXE%\" (del /f /q \"%OFM_EXE%\" 2>nul & if exist \"%OFM_EXE%\" ping -n 2 127.0.0.1 >nul)) & rmdir \"%OFM_DIR%\" 2>nul\"")
        { UseShellExecute = false, CreateNoWindow = true, WorkingDirectory = Path.GetTempPath() };
        i.EnvironmentVariables["OFM_EXE"] = Cfg.Copia;
        i.EnvironmentVariables["OFM_DIR"] = Cfg.Dados;
        using (Process.Start(i)) { }
    }
}

class JanelaRemover : Form
{
    public JanelaRemover()
    {
        Text = "Desinstalar o OpenFriM";
        Icon = Icon.ExtractAssociatedIcon(Assembly.GetExecutingAssembly().Location);
        Font = new Font("Segoe UI", 9.5f);
        AutoScaleMode = AutoScaleMode.Dpi;
        ClientSize = new Size(540, 250);
        FormBorderStyle = FormBorderStyle.FixedDialog;
        MaximizeBox = MinimizeBox = false;
        StartPosition = FormStartPosition.CenterScreen;
        var t = new Label { Text = "Remover o OpenFriM deste computador?", Font = new Font("Segoe UI", 13f, FontStyle.Bold), Location = new Point(18, 14), AutoSize = true };
        var s = new Label
        {
            Text = "Pasta:\n" + (Cfg.Instalado() ?? "o programa já não está na pasta; saem os atalhos e o registro"),
            Location = new Point(20, 52), Size = new Size(500, 42), AutoEllipsis = true
        };
        var f = new Label
        {
            Text = "Seus modelos, as configurações e outros arquivos que estiverem na pasta ficam.",
            Location = new Point(20, 98), Size = new Size(500, 42)
        };
        var ops = new CheckBox { Text = "Remover também o OpenSees 3.8.0 (outros programas podem usar)", Enabled = Directory.Exists(Cfg.PastaOps) };
        ops.SetBounds(20, 142, 500, 26);
        var sim = new Button { Text = "Desinstalar" };
        sim.SetBounds(308, 200, 104, 32);
        var nao = new Button { Text = "Cancelar", DialogResult = DialogResult.Cancel };
        nao.SetBounds(420, 200, 100, 32);
        Controls.AddRange(new Control[] { t, s, f, ops, sim, nao });
        CancelButton = nao;
        Shown += delegate { nao.Focus(); };
        nao.Click += delegate { Close(); };
        sim.Click += delegate
        {
            sim.Enabled = nao.Enabled = false;
            UseWaitCursor = true;
            Update();
            try { Instalacao.Desinstalar(ops.Checked); }
            catch (Exception e)
            {
                UseWaitCursor = false;
                sim.Enabled = nao.Enabled = true;
                MessageBox.Show(this, "Não deu certo: " + e.Message, Text, MessageBoxButtons.OK, MessageBoxIcon.Error);
                return;
            }
            UseWaitCursor = false;
            MessageBox.Show(this, "OpenFriM removido.", Text, MessageBoxButtons.OK, MessageBoxIcon.Information);
            Close();
        };
    }
}

class Janela : Form
{
    readonly CheckBox cbOps = new CheckBox(), cbLic = new CheckBox();
    readonly Button bt = new Button(), btFechar = new Button(), btPasta = new Button();
    readonly TextBox ePasta = new TextBox();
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
        ClientSize = new Size(600, 520);
        FormBorderStyle = FormBorderStyle.FixedDialog;
        MaximizeBox = false;
        StartPosition = FormStartPosition.CenterScreen;
        var t = new Label { Text = Text, Font = new Font("Segoe UI", 16f, FontStyle.Bold), Location = new Point(20, 14), AutoSize = true };
        var s = new Label
        {
            Text = atualizar ? "Pasta do programa:" : "Pasta de instalação (a sugerida não pede administrador):",
            Location = new Point(22, 54), Size = new Size(556, 22)
        };
        ePasta.SetBounds(22, 78, 446, 26);
        ePasta.Text = Cfg.Destino;
        ePasta.AccessibleName = "Pasta de instalação";
        ePasta.ReadOnly = atualizar;
        btPasta.Text = "Procurar…";
        btPasta.SetBounds(478, 76, 100, 29);
        btPasta.Enabled = !atualizar;
        btPasta.Click += delegate
        {
            using (var d = new FolderBrowserDialog { Description = "Onde instalar? O programa fica numa subpasta OpenFriM.", ShowNewFolderButton = true })
                if (d.ShowDialog(this) == DialogResult.OK) ePasta.Text = Cfg.Normalizar(d.SelectedPath);
        };
        cbOps.Text = "Instalar também o OpenSees 3.8.0 (baixado agora do site oficial, 36 MB)";
        cbOps.SetBounds(22, 116, 556, 26);
        cbOps.Checked = true;
        var lic = new TextBox { Multiline = true, ReadOnly = true, ScrollBars = ScrollBars.Vertical, Text = Licenca(), AccessibleName = "Licença do OpenSees" };
        lic.SetBounds(22, 148, 556, 190);
        cbLic.Text = "Li e aceito a licença do OpenSees (ensino, pesquisa e uso interno)";
        cbLic.SetBounds(22, 344, 556, 26);
        estado.SetBounds(22, 390, 556, 46);
        barra.SetBounds(22, 440, 556, 16);
        bt.Text = atualizar ? "Atualizar" : "Instalar";
        bt.SetBounds(368, 472, 100, 32);
        btFechar.Text = "Cancelar";
        btFechar.SetBounds(478, 472, 100, 32);
        Controls.AddRange(new Control[] { t, s, ePasta, btPasta, cbOps, lic, cbLic, estado, barra, bt, btFechar });
        AcceptButton = bt;
        if (File.Exists(Cfg.ExeOps))
        {
            cbOps.Text = "O OpenSees 3.8.0 já está instalado";
            cbOps.Enabled = false;
        }
        else if (atualizar) cbOps.Checked = false;         // quem não quis o OpenSees não é perguntado a cada atualização
        // o aceite é sempre do usuário: a caixa abre desmarcada e só libera com a licença rolada até o fim. Atualizar não
        // instala o OpenSees de novo: nem mostra a licença
        bool pedir = !(atualizar && File.Exists(Cfg.ExeOps));
        cbLic.Checked = cbLic.Enabled = false;
        var dica = new Label { Text = "Role a licença até o fim para poder aceitar.", ForeColor = SystemColors.GrayText };
        dica.SetBounds(40, 368, 538, 20);
        Controls.Add(dica);
        var fim = new System.Windows.Forms.Timer { Interval = 150 };
        fim.Tick += delegate
        {
            if (!lic.Visible || lic.GetCharIndexFromPosition(new Point(lic.ClientSize.Width - 4, lic.ClientSize.Height - 4)) < lic.Text.TrimEnd().Length - 1) return;
            fim.Stop();
            cbLic.Enabled = true;
            dica.Visible = false;
        };
        fim.Start();
        FormClosed += delegate { fim.Dispose(); };
        EventHandler liga = delegate { 
            bool mostra = pedir && cbOps.Checked;
            cbLic.Visible = lic.Visible = mostra;
            dica.Visible = mostra && !cbLic.Enabled;
            bt.Enabled = !mostra || cbLic.Checked;
        };
        cbOps.CheckedChanged += liga;
        cbLic.CheckedChanged += liga;
        liga(null, null);
        bt.Click += delegate { if (pronto) Abrir(); else Iniciar(); };
        btFechar.Click += delegate { Close(); };
        FormClosing += (o, e) => { if (instalando) e.Cancel = true; };
        Shown += delegate { lic.Select(0, 0); (lic.Visible ? (Control)lic : bt).Focus(); };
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
        try { Cfg.Destino = ePasta.Text = Cfg.Normalizar(ePasta.Text); }
        catch (ArgumentException e) { estado.Text = "Confira a pasta: " + e.Message; ePasta.Focus(); return; }
        instalando = true;
        bt.Enabled = btFechar.Enabled = btPasta.Enabled = cbOps.Enabled = cbLic.Enabled = false;
        ePasta.ReadOnly = true;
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
                btPasta.Enabled = !atualizar;
                ePasta.ReadOnly = atualizar;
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
                string p = args.FirstOrDefault(a => a.StartsWith("/pasta:", StringComparison.OrdinalIgnoreCase));
                if (p != null) Cfg.Destino = Cfg.Normalizar(p.Substring(7));
                if (tem("/desinstalar")) Instalacao.Desinstalar(tem("/comopensees"));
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
            Application.Run(new JanelaRemover());
            return 0;
        }
        Application.Run(new Janela(tem("/atualizar")));
        return 0;
    }
}
