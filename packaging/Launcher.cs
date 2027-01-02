// The Windows entry point: unpacks the support files, installs the pinned build tools on first use and starts tools/desktop.py.
// Adapted from my Tourist Trophy port. GameFolder.cs decides where the files go when nobody says it with --data-dir. StartWindow.cs asks for the disc
// image and the settings when the program is started without options.
using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.IO.Pipes;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;

[assembly: AssemblyTitle("WRC 4 Recomp")]
[assembly: AssemblyProduct("WRC 4 Recomp")]
[assembly: AssemblyDescription("Builds and starts WRC 4 from your own PlayStation 2 disc")]
[assembly: AssemblyCompany("PipeKnight")]
[assembly: AssemblyCopyright("Copyright (c) 2026 PipeKnight, MIT licence")]
[assembly: AssemblyVersion("@NUMBER@.0")]
[assembly: AssemblyFileVersion("@NUMBER@.0")]
[assembly: AssemblyInformationalVersion("@VERSION@")]

class Launcher {
    const string Title = "WRC 4 Recomp", Files = "WRC4Recomp";

    [DllImport("kernel32.dll")]
    static extern uint GetConsoleProcessList(uint[] list, uint size);

    [DllImport("kernel32.dll")]
    static extern bool FreeConsole();

    [DllImport("kernel32.dll")]
    static extern bool SetStdHandle(int which, IntPtr handle);

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)]
    static extern IntPtr CreateJobObject(IntPtr security, string name);

    [DllImport("kernel32.dll")]
    static extern bool SetInformationJobObject(IntPtr job, int kind, byte[] limits, uint size);

    [DllImport("kernel32.dll")]
    static extern bool AssignProcessToJobObject(IntPtr job, IntPtr process);

    // Whoever ends this program ends only this one process. Windows then ends the installer, the setup or the game with it, because nobody else holds
    // the job. Without that they would go on unseen, and the next start would wait for them. From my port of the first WRC (1c14f6d).
    static IntPtr together;
    static bool EndTogether(bool wanted) {
        var limits = new byte[144];  // JOBOBJECT_EXTENDED_LIMIT_INFORMATION of a 64-bit program
        if (wanted) limits[17] = 0x20;  // LimitFlags at 16: JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE, 0x2000
        return SetInformationJobObject(together, 9, limits, (uint)limits.Length);
    }

    static void TieTogether() {
        together = CreateJobObject(IntPtr.Zero, null);
        if (together == IntPtr.Zero || !EndTogether(true) || !AssignProcessToJobObject(together, Process.GetCurrentProcess().Handle))
            Console.Error.WriteLine("The parts of the setup are not tied together");
    }

    static AnonymousPipeServerStream input;  // stays open as long as this program runs

    // Once FreeConsole has closed the console, the number of its input means nothing, and whoever started this program can leave such a number too.
    // Python then fails with "[WinError 50] The request is not supported". No program behind this one reads its input, so all get an empty one.
    static void EmptyInput() {
        input = new AnonymousPipeServerStream(PipeDirection.Out, HandleInheritability.Inheritable);
        if (SetStdHandle(-10, input.ClientSafePipeHandle.DangerousGetHandle())) input.SafePipeHandle.Close();
    }

    // A quick look before anything is downloaded; tools/disc.py does the full check. Returns null for the right disc.
    static string WrongDisc(string path) {
        int[,] layouts = {{2048, 0}, {2352, 24}, {2352, 16}, {2336, 8}, {2448, 24}};
        using (var file = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite)) {
            var sector = new byte[2048];
            for (int i = 0; i < layouts.GetLength(0); ++i) {
                Func<int, string> read = lba => {
                    file.Position = (long)lba * layouts[i, 0] + layouts[i, 1];
                    int got = 0, n;
                    while (got < sector.Length && (n = file.Read(sector, got, sector.Length - got)) > 0) got += n;
                    return got == sector.Length ? Encoding.ASCII.GetString(sector) : "";
                };
                string volume = read(16);
                if (volume.Length < 6 || volume.Substring(1, 5) != "CD001") continue;
                // The root directory says where SYSTEM.CNF is; on this disc it can lie behind the big data file. The size need not be whole sectors.
                read(16);
                int root = BitConverter.ToInt32(sector, 158), size = BitConverter.ToInt32(sector, 166), config = -1;
                for (int part = 0; part < Math.Min((size + 2047) / 2048, 64) && config < 0; ++part) {
                    read(root + part);
                    for (int at = 0; at + 33 < sector.Length && sector[at] > 33 && at + sector[at] <= sector.Length; at += sector[at])
                        if (sector[at + 32] >= 10 && at + 43 <= sector.Length &&
                            Encoding.ASCII.GetString(sector, at + 33, 10).ToUpperInvariant() == "SYSTEM.CNF") config = BitConverter.ToInt32(sector, at + 2);
                }
                if (config <= 0) return "This image has no SYSTEM.CNF, so it is not a complete PlayStation 2 game disc.";
                string start = read(config);
                if (Regex.IsMatch(start, @"BOOT2\s*=\s*cdrom0:\\?SCES_523\.89", RegexOptions.IgnoreCase)) return null;
                // Name what is there: a report with this line tells which disc it was.
                Match boot = Regex.Match(start, @"BOOT2\s*=\s*([\x21-\x7e]{1,60})"), version = Regex.Match(start, @"VER\s*=\s*([\x21-\x7e]{1,20})");
                return "This disc starts " + (boot.Success ? boot.Groups[1].Value : "no PlayStation 2 program") + ", version " +
                    (version.Success ? version.Groups[1].Value : "not named") + ". Expected WRC 4, Europe, SCES-52389: cdrom0:\\SCES_523.89;1.";
            }
        }
        return "This file is not a PlayStation 2 disc image (.iso).";
    }

    // CMake reads its own folder as a pattern, so with square brackets in the path it does not find its list of compilers. The short name of the folder
    // does not help under Wine, where CMake gets the long one again. A copy, without the manual, does.
    static string CMakeBin(string portable, string tmp) {
        string root = Path.Combine(portable, "cmake"), copy = Path.Combine(tmp, "cmake");
        if (root.Contains("[")) {
            if (copy.Contains("[")) throw new IOException("CMake needs a temporary folder without square brackets.");
            foreach (string file in Directory.EnumerateFiles(root, "*", SearchOption.AllDirectories)) {
                string name = file.Substring(root.Length + 1), target = Path.Combine(copy, name);
                if (Regex.IsMatch(name, @"^(doc|man)\\|\\Help\\") || File.Exists(target)) continue;
                Directory.CreateDirectory(Path.GetDirectoryName(target));
                File.Copy(file, target);
            }
            root = copy;
        }
        return Path.Combine(root, "bin");
    }

    static string Quote(string value) {
        return "\"" + Regex.Replace(value, "(\\\\*)(\"|$)", m =>
            m.Groups[1].Value + m.Groups[1].Value + (m.Groups[2].Length == 0 ? "" : "\\\"")) + "\"";
    }

    static int Run(string file, List<string> args, bool quiet = false) {
        var start = new ProcessStartInfo(file, String.Join(" ", args.ConvertAll(Quote)));
        start.UseShellExecute = false;
        start.CreateNoWindow = start.RedirectStandardOutput = start.RedirectStandardError = quiet;
        using (var child = Process.Start(start)) {
            if (quiet) {  // without a console the messages have to be passed on to whoever started this program
                var said = new[] {child.StandardOutput.BaseStream.CopyToAsync(Console.OpenStandardOutput()),
                    child.StandardError.BaseStream.CopyToAsync(Console.OpenStandardError())};
                try { Task.WaitAll(said); } catch (AggregateException) {}
            }
            child.WaitForExit();
            return child.ExitCode;
        }
    }

    const string Begin = "The setup stopped: ";  // as in tools/failure.py

    // The words for a program that Windows does not start, or null. From WRC: Rally Evolved.
    static string Stopped(Exception e) {
        var refused = e as Win32Exception;
        int code = refused == null ? 0 : refused.NativeErrorCode;
        if (code == 5) return "Windows refused to start a program (error 5, access denied). A security program, such as a virus scanner, may have stopped it.";
        if (code == 225 || code == 226) return "A virus scanner on this computer stopped a program (Windows error " + code + ").";
        if (code == 577 || code == 1260 || code == 4551) return "A security feature of Windows, such as Smart App Control, stopped a program (Windows error " + code + ").";
        return null;
    }

    // The last lines of a setup that failed before Python could write a log of it.
    static string Record(string logs, string reason) {
        string said = Begin + Regex.Replace(reason.Trim(), @"\s+", " ");
        try {
            Directory.CreateDirectory(logs);
            File.WriteAllText(Path.Combine(logs, "setup-" + DateTime.Now.ToString("yyyyMMdd-HHmmss", CultureInfo.InvariantCulture) + ".log"),
                Title + " @VERSION@, setup\n" + Environment.OSVersion + "\n" + said + "\n");
        } catch (IOException) {} catch (UnauthorizedAccessException) {}
        return said;
    }

    // What the setup that began at SINCE wrote at the end of its log, or null.
    static string Told(string logs, DateTime since) {
        try {
            foreach (string file in Directory.GetFiles(logs, "setup-*.log")) {
                if (File.GetLastWriteTimeUtc(file) < since) continue;
                string text = File.ReadAllText(file);
                int at = text.LastIndexOf(Begin, StringComparison.Ordinal);
                if (at >= 0) return text.Substring(at).Trim();
            }
        } catch (IOException) {} catch (UnauthorizedAccessException) {}
        return null;
    }

    static string Elsewhere(string said, bool named) {
        return named || !Regex.IsMatch(said, @"drive is full|MB are free on the drive|not enough free disk space|not enough space", RegexOptions.IgnoreCase) ? "" :
            "\n\nTo move the game's files to another drive, hold Shift while you start this program.";
    }

    static int InstallTools(string powershell, string tmp, string portable, bool play) {
        string key;
        using (var hash = SHA256.Create())
            key = BitConverter.ToString(hash.ComputeHash(Encoding.UTF8.GetBytes(Path.GetFullPath(portable).ToUpperInvariant())));
        // Two first starts at once must not unpack into the same folder.
        using (var gate = new Mutex(false, @"Local\WRC4.Tools." + key)) {
            try {
                if (!gate.WaitOne(TimeSpan.FromMinutes(30))) throw new TimeoutException("Another tool installation is still running.");
            } catch (AbandonedMutexException) {}
            try {
                var options = new List<string> {"-NoProfile", "-NonInteractive", "-ExecutionPolicy", "RemoteSigned",
                    "-File", Path.Combine(tmp, "portable.ps1"), "-Dir", portable};
                if (play) options.Add("-Play");
                return Run(powershell, options);
            } finally {
                gate.ReleaseMutex();
            }
        }
    }

    const string Settings = "start.txt";
    // The one choice that the window shares with the F1 menu, which keeps it in keys.ini: both always show the same.
    static readonly string[] Pictures = {"--original-aspect", "--widescreen", "--wide-camera"}, PictureWords = {"4:3", "16:9", "wide"};
    static readonly StartWindow.Setting picture = new StartWindow.Setting("picture", "Picture format", "4:3", "16:9, stretched|--widescreen",
        "Wide race camera: more road, nothing stretched|--wide-camera");

    static int KeptPicture(string data) {
        string keys = data == null ? null : Path.Combine(data, "keys.ini");
        if (!File.Exists(keys)) return 0;
        Match line = Regex.Match(File.ReadAllText(keys), @"^[ \t]*picture_format[ \t]*=[ \t]*([^\s#]+)", RegexOptions.Multiline | RegexOptions.IgnoreCase);
        return line.Success ? Math.Max(0, Array.IndexOf(PictureWords, line.Groups[1].Value.ToLowerInvariant())) : 0;
    }

    static List<string> Chosen(int kept) {  // the options of the window; the picture format only when it is another one than before
        List<string> options = window.Arguments();
        options.RemoveAll(option => Array.IndexOf(Pictures, option) >= 0);
        if (picture.Chosen != kept) options.AddRange(new[] {Pictures[picture.Chosen], "--remember-picture"});
        return options;
    }

    static readonly StartWindow window = new StartWindow(Title, "Your WRC 4 disc image (Europe, SCES-52389), .iso",
        "The wide race camera shows more of the road at the sides, and the speedometer and the other displays keep their shape.\r\nEverything else, such as the keys and the look of the picture, is in the menu under F1 while you play.", WrongDisc,
        new StartWindow.Setting("display", "Display", "Window", "Full screen|--fullscreen"),
        new StartWindow.Setting("resolution", "Resolution", "As set in the F1 menu", "Auto: 2x, and 1x if that is too slow|--scale auto", "1x, as on the PS2: the fastest|--scale 1",
            "2x|--scale 2", "3x|--scale 3", "4x, for strong graphics cards|--scale 4", "1x with fewer threads, for weak processors|--scale low-spec"),
        picture,
        new StartWindow.Setting("vsync", "VSync", "As set in the F1 menu", "On: no tearing|--vsync on", "Off: less delay|--vsync off"),
        new StartWindow.Setting("controls", "Controls", "Controller or keyboard", "Controller with the triggers as pedals|--controls racing-triggers", "Steering wheel and pedals|--controls wheel"),
        new StartWindow.Setting("graphics", "Graphics", "Automatic", "Direct3D 12|--api dx12", "Vulkan|--api vulkan"),
        new StartWindow.Setting("helpers", "Helper threads", "Off", "On: may be faster at 2x and more (new, on trial)|--helper-threads on"));

    static string Option(List<string> args, string name) {
        int i = args.IndexOf(name);
        return i >= 0 && i + 1 < args.Count ? args[i + 1] : null;
    }

    [STAThread]
    static int Main(string[] command) {
        var args = new List<string>(command);
        if (args.Contains("--version")) {
            Console.WriteLine(Title + " " + Assembly.GetExecutingAssembly()
                .GetCustomAttribute<AssemblyInformationalVersionAttribute>().InformationalVersion);
            return 0;
        }
        if (args.Contains("--help") || args.Contains("-h")) {
            Console.WriteLine(Title + " --disc IMAGE [--inspect-disc | --prepare | --direct]");
            Console.WriteLine("  IMAGE is your own WRC 4 disc (Europe, SCES-52389): .iso");
            Console.WriteLine("  --settings shows the start window, also when it is switched off");
            Console.WriteLine("  --move [DIR] moves the game's files to another folder; without DIR a window asks for it");
            Console.WriteLine("  --where lists where the game's files are");
            Console.WriteLine("  [--data-dir DIR] [--setup-dir DIR] [--jobs N] [--cpu auto|avx2|sse4.1|sse2] [--frames N] [--no-card]");
            Console.WriteLine("  [--controls classic|racing-triggers|wheel]");
            Console.WriteLine("  [--fullscreen] [--size WIDTHxHEIGHT] [--scale auto|1|2|3|4|low-spec] [--vsync on|off] [--helper-threads on|off]");
            Console.WriteLine("  [--original-aspect | --widescreen | --wide-camera]");
            Console.WriteLine("  [--api auto|dx12|vulkan|software] [--presentation standard|sdl]");
            return 0;
        }
        bool asked = args.Remove("--settings"), interactive = args.Count == 0;
        // A launcher starts the finished game: no empty console window of our own beside it. One that somebody else uses, such as a terminal, stays.
        bool quiet = args.Contains("--direct") && GetConsoleProcessList(new uint[2], 2) < 2;
        if (quiet) FreeConsole();
        EmptyInput();
        string plain = Path.Combine(Path.GetTempPath(), "wrc-" + Guid.NewGuid().ToString("N")), tmp = plain, logs = null;
        bool named = false;
        DateTime begun = DateTime.UtcNow;
        IDisposable held = null;
        try {
            var folder = new GameFolder(Title, Files, 2560L << 20, 614L << 20, "cache", "WRC4.ps2", "keys.ini", "disc.txt") {Card = "WRC4.ps2"};
            string data = Option(args, "--data-dir");
            named = data != null;  // RecompLauncher and whoever else says where; then nothing here changes
            data = named ? Path.GetFullPath(data) : folder.Find(interactive);
            if (args.Contains("--where")) {
                string at = data ?? folder.Usual, temp = named ? Path.GetTempPath() : Path.Combine(at, @"cache\temp");
                foreach (string line in new[] {"Everything|" + at, "Memory card|" + Path.Combine(at, "WRC4.ps2"), "Keys|" + Path.Combine(at, "keys.ini"),
                    "Quick saves|" + Path.Combine(at, "states"), "Logs|" + Path.Combine(at, "logs"), "Build tools|" + Path.Combine(at, @"cache\portable"),
                    "Compiled game|" + (Option(args, "--setup-dir") ?? Path.Combine(at, @"cache\setup")), "Temporary files|" + temp})
                    Console.WriteLine(line.Split('|')[0].PadRight(17) + line.Split('|')[1]);
                if (data == null) Console.WriteLine("Nothing is there yet. The first start asks for the folder.");
                return 0;
            }
            if (args.Contains("--move") || (interactive && data != null && Control.ModifierKeys == Keys.Shift)) return Move(folder, data, Option(args, "--move"));
            if (data == null && !interactive) data = folder.Usual;
            string remembered = data == null ? null : Path.Combine(data, "disc.txt");
            if (interactive) {  // the disc image and the settings of the last time, or ask
                string image = File.Exists(remembered) ? File.ReadAllText(remembered).Trim() : "";
                if (data != null) window.Load(Path.Combine(data, Settings));
                int kept = picture.Chosen = KeptPicture(data);
                if ((window.Always || asked || Control.ModifierKeys == Keys.Control || !File.Exists(image)) && !window.Show(ref image)) return 0;
                args.AddRange(new[] {"--disc", image});
                args.AddRange(Chosen(kept));
            }
            string disc = Option(args, "--disc");
            if (disc == null && !args.Contains("--inspect-disc") && File.Exists(remembered)) {  // only options given: the disc image of the last time
                string last = File.ReadAllText(remembered).Trim();
                if (File.Exists(last)) args.AddRange(new[] {"--disc", disc = last});
            }
            if (disc == null) throw new ArgumentException("No disc image known yet: add --disc IMAGE, or start once without options and choose it");
            string wrong = WrongDisc(disc);
            if (wrong != null) {
                if (args.Contains("--prepare")) Console.WriteLine("wrong-input game " + wrong);  // RecompLauncher asks again
                throw new InvalidDataException(wrong);
            }
            if (args.Contains("--inspect-disc")) {
                Console.WriteLine("SCES-52389");
                return 0;
            }
            if (interactive) {
                if (data == null) {  // the first start: where do the files go?
                    data = folder.Ask(null);
                    if (data == null) return 0;
                    folder.Remember(data);
                }
                Directory.CreateDirectory(data);
                File.WriteAllText(Path.Combine(data, "disc.txt"), disc);
                window.Save(Path.Combine(data, Settings));
                File.WriteAllText(Path.Combine(data, GameFolder.About), About);
            }
            if (!named) {  // temporary files, those of the build tools and of the game included, stay in the one folder as well
                Console.WriteLine("The game's files are in " + data);
                if (interactive) Console.WriteLine("To move them, hold Shift while you start this program, or start it with --move.");
                if (interactive && !window.Always) Console.WriteLine("To see the start window again, hold Ctrl while you start this program, or start it with --settings.");
                tmp = GameFolder.Temporary(data, out held);
                Environment.SetEnvironmentVariable("TEMP", tmp);
                Environment.SetEnvironmentVariable("TMP", tmp);
                Environment.SetEnvironmentVariable("PSModuleAnalysisCachePath", Path.Combine(tmp, "modules"));
            }
            if (!args.Contains("--direct")) logs = Path.Combine(data, "logs");  // from here on a failure is one of the setup
            TieTogether();
            Directory.CreateDirectory(tmp);
            using (var resource = Assembly.GetExecutingAssembly().GetManifestResourceStream("Support"))
            using (var archive = new ZipArchive(resource)) archive.ExtractToDirectory(tmp);
            Environment.SetEnvironmentVariable("WRC4_DATA", data);
            string portable = Path.Combine(data, "cache", "portable");
            // After a finished setup tools/tidy.py deletes the tools that only a setup needs, and says so in this file.
            string tidied = Path.Combine(portable, "tidied.txt");
            bool direct = args.Contains("--direct"), play = File.Exists(tidied);
            // UTF-8 for all that Python reads and prints. In the old code page of Windows some letters of a folder's name stop the setup.
            args.InsertRange(0, new[] {"-I", "-X", "utf8", "-B", Path.Combine(tmp, @"tools\desktop.py")});
        start:
            if (!direct) {
                string powershell = Path.Combine(Environment.SystemDirectory, @"WindowsPowerShell\v1.0\powershell.exe");
                // Modules of PowerShell 7 do not load in Windows PowerShell.
                Environment.SetEnvironmentVariable("PSModulePath", Path.Combine(Path.GetDirectoryName(powershell), "Modules"));
                string reason = Path.Combine(tmp, "reason.txt");
                Environment.SetEnvironmentVariable("SETUP_REASON", reason);
                int status = InstallTools(powershell, tmp, portable, play);
                if (status != 0) throw new InvalidOperationException("The build tools could not be installed" +
                    (File.Exists(reason) ? ": " + File.ReadAllText(reason) : " (PowerShell ended with code " + status + "); see the messages above."));
                if (!play && File.Exists(tidied)) File.Delete(tidied);  // only now, so that a finished game still starts when the tools could not be fetched
            }
            string python = Path.Combine(portable, @"python\python.exe");
            if (!File.Exists(python)) throw new InvalidOperationException(logs == null ? "The game is not prepared yet; run --prepare"
                : "The build tools lack python.exe, although they were installed. A virus scanner may have removed it.");
            var path = new List<string>();
            if (!direct && !play) path.Add(CMakeBin(portable, tmp.Contains("[") ? plain : tmp));
            foreach (string sub in new[] {@"llvm-mingw\bin", "ninja", "python"}) path.Add(Path.Combine(portable, sub));
            path.Add(Environment.SystemDirectory);
            Environment.SetEnvironmentVariable("PATH", String.Join(";", path));
            Environment.SetEnvironmentVariable("CXX", "clang++");
            Environment.SetEnvironmentVariable("WRC4_TOOLS", play ? "tidied" : null);
            int code = Run(python, args, quiet);
            if (code == 8 && play && !direct) {  // NEED_TOOLS in tools/desktop.py, after an update for example
                const string again = "The game has to be compiled again, because of an update or because its files changed. That needs about 115 MB of build tools from the internet.";
                Console.WriteLine(again);
                Console.WriteLine("progress 0.01 Downloading about 115 MB of build tools");
                if (interactive && MessageBox.Show(again + "\n\nMemory card, keys and quick saves stay as they are.", Title, MessageBoxButtons.OKCancel) != DialogResult.OK) return 0;
                play = false;
                goto start;
            }
            EndTogether(false);  // the player's editor with keys.ini, opened from the game, belongs to the job too: it stays open. From my R: Racing Evolution port (be22391)
            string told = code != 0 && code != 3 && interactive ? Told(logs, begun) : null;
            if (code == 3 && interactive) MessageBox.Show("The game is already running. Close it before you start it again.", Title);
            else if (told != null) MessageBox.Show(told + "\n\nThis is also in the newest file in " + logs + Elsewhere(told, named), Title);
            else if (code != 0 && interactive) MessageBox.Show("WRC 4 stopped with an error. The console window and the logs folder in\n" +
                data + "\nsay why.", Title);
            return code;
        } catch (Exception e) {
            string said = logs == null ? "Error: " + e.Message : Record(logs, e.Message + (Stopped(e) != null ? " " + Stopped(e) : ""));
            Console.Error.WriteLine(said);
            if (interactive || (args.Count == 1 && args[0] == "--move")) MessageBox.Show(logs == null ? e.Message : said + Elsewhere(said, named), Title);
            return 1;
        } finally {
            if (held != null) held.Dispose();
            foreach (string made in new[] {tmp, plain})
                try { if (Directory.Exists(made)) Directory.Delete(made, true); } catch (IOException) {} catch (UnauthorizedAccessException) {}
        }
    }

    const string About = Title + "\r\n\r\nEverything of the game is in this folder: memory card, keys, quick saves, logs, the build tools and the compiled game.\r\n" +
        "To remove the game, delete this folder. " + Files + ".txt beside it, or in %LOCALAPPDATA%, only says where the folder is.\r\n" +
        "To move it, hold Shift while you start the program, or start the program with --move.\r\n" +
        "To see the start window again after switching it off, hold Ctrl while you start the program, or start the program with --settings.\r\n";

    static int Move(GameFolder folder, string from, string to) {
        if (from == null || !Directory.Exists(from)) throw new IOException("There are no files of the game to move yet.");
        GameFolder.CheckNotRunning(from);
        bool ask = to == null;
        if (ask && (to = folder.Ask(from)) == null) return 0;
        to = folder.Move(from, to, Console.WriteLine);
        Console.WriteLine("The game's files are in " + to);
        if (ask) MessageBox.Show("The game's files are now in\n" + to + (Directory.Exists(from) ? "\n\nSome files could not be deleted and are still in\n" + from : ""), Title);
        return 0;
    }
}
