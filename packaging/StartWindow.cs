// The window before the game on Windows: the disc image and the settings. The game's Launcher.cs hands it its names and its list of settings, so this
// file is the same in all my ports that use it. What it offers was first in the start window of my WRC: Rally Evolved port. No other program is needed.
using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Windows.Forms;

class StartWindow {
    // One line of the window. A choice is "text" or "text|options", where the options go to tools/desktop.py; the first choice is the one without a file.
    public class Setting {
        public readonly string Name, Label;
        public readonly string[] Texts, Options;
        public int Chosen;
        public Setting(string name, string label, params string[] choices) {
            Name = name;
            Label = label;
            Texts = Array.ConvertAll(choices, choice => choice.Split('|')[0]);
            Options = Array.ConvertAll(choices, choice => choice.Contains("|") ? choice.Split('|')[1] : "");
        }
    }

    readonly string title, disc, note;
    readonly Func<string, string> wrong;  // says what is wrong with an image, null if it is the right disc
    readonly Setting[] settings;
    public bool Always = true;  // show the window at every start

    public StartWindow(string title, string disc, string note, Func<string, string> wrong, params Setting[] settings) {
        this.title = title;
        this.disc = disc;
        this.note = note;
        this.wrong = wrong;
        this.settings = settings;
    }

    // The file keeps the options, not the number of a line, so a newer version may offer more or order them anew. What it does not know is left out.
    public void Load(string file) {
        if (!File.Exists(file)) return;
        foreach (string line in File.ReadAllLines(file)) {
            int at = line.IndexOf('=');
            if (at < 0) continue;
            string name = line.Substring(0, at).Trim(), value = line.Substring(at + 1).Trim();
            if (name == "window") Always = value != "off";
            foreach (Setting setting in settings)
                if (setting.Name == name) setting.Chosen = Math.Max(0, Array.IndexOf(setting.Options, value));
        }
    }

    public void Save(string file) {
        var lines = new List<string> {"# What the start window of " + title + " remembers. Deleting this file brings the window and its first settings back."};
        lines.Add("window = " + (Always ? "on" : "off"));
        foreach (Setting setting in settings) lines.Add(setting.Name + " = " + setting.Options[setting.Chosen]);
        File.WriteAllLines(file, lines);
    }

    public List<string> Arguments() {
        var all = new List<string>();
        foreach (Setting setting in settings) all.AddRange(setting.Options[setting.Chosen].Split(new[] {' '}, StringSplitOptions.RemoveEmptyEntries));
        return all;
    }

    string Problem(string image) {
        if (image.Length == 0) return "Please choose your disc image first.";
        try {
            return File.Exists(image) ? wrong(image) : "There is no such file: " + image;
        } catch (Exception e) {
            if (e is IOException || e is UnauthorizedAccessException || e is ArgumentException || e is NotSupportedException) return e.Message;
            throw;
        }
    }

    // Returns false if the player closes the window. Only an image that fits lets the game start.
    public bool Show(ref string image) {
        string chosen = image;
        Application.EnableVisualStyles();
        using (var form = new Form()) {
            form.Text = title;
            try { form.Font = new Font(SystemFonts.MessageBoxFont.FontFamily, 9f); } catch (ArgumentException) {}  // Wine without fonts of its own
            form.AutoScaleDimensions = new SizeF(96, 96);
            form.AutoScaleMode = AutoScaleMode.Dpi;
            form.FormBorderStyle = FormBorderStyle.FixedDialog;
            form.MaximizeBox = false;
            form.StartPosition = FormStartPosition.CenterScreen;
            try { form.Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch (ArgumentException) {} catch (IOException) {}
            var text = new Label {Left = 14, Top = 12, Width = 532, Height = 18, UseMnemonic = false, Text = disc};
            var path = new TextBox {Left = 14, Top = 32, Width = 440, Name = "image", Text = image, AccessibleName = disc};
            var browse = new Button {Left = 462, Top = 30, Width = 84, Height = 25, Text = "Browse..."};
            var state = new Label {Left = 14, Top = 60, Width = 532, Height = 34, UseMnemonic = false, ForeColor = Color.Firebrick};
            form.Controls.AddRange(new Control[] {text, path, browse, state});
            int top = 98;
            var boxes = new List<ComboBox>();
            foreach (Setting setting in settings) {
                form.Controls.Add(new Label {Left = 14, Top = top + 4, Width = 130, Height = 20, UseMnemonic = false, Text = setting.Label});
                var box = new ComboBox {Left = 150, Top = top, Width = 396, DropDownStyle = ComboBoxStyle.DropDownList, Name = setting.Name, AccessibleName = setting.Label};
                box.Items.AddRange(setting.Texts);
                box.SelectedIndex = setting.Chosen;
                boxes.Add(box);
                form.Controls.Add(box);
                top += 31;
            }
            var hint = new Label {Left = 14, Top = top + 6, Width = 532, Height = 50, UseMnemonic = false, Text = note};
            var always = new CheckBox {Left = 14, Top = top + 62, Width = 330, Height = 24, Text = "Show this window at every start", Checked = Always};
            var start = new Button {Left = 346, Top = top + 60, Width = 108, Height = 27, Text = "Start the game"};
            var quit = new Button {Left = 462, Top = top + 60, Width = 84, Height = 27, Text = "Quit", DialogResult = DialogResult.Cancel};
            form.Controls.AddRange(new Control[] {hint, always, start, quit});
            form.ClientSize = new Size(560, top + 100);
            path.TextChanged += (s, e) => state.Text = "";
            browse.Click += (s, e) => {
                using (var dialog = new OpenFileDialog {Title = disc, Filter = "PS2 disc image|*.iso"}) {
                    if (dialog.ShowDialog(form) != DialogResult.OK) return;
                    path.Text = dialog.FileName;
                    state.Text = Problem(path.Text) ?? "";
                }
            };
            start.Click += (s, e) => {
                string picked = path.Text.Trim().Trim('"');
                state.Text = Problem(picked) ?? "";
                if (state.Text.Length > 0) return;
                chosen = Path.GetFullPath(picked);
                form.DialogResult = DialogResult.OK;
            };
            form.AcceptButton = start;
            form.CancelButton = quit;
            form.Shown += (s, e) => { if (path.Text.Length == 0) browse.Focus(); else start.Focus(); };
            if (form.ShowDialog() != DialogResult.OK) return false;
            for (int i = 0; i < boxes.Count; ++i) settings[i].Chosen = boxes[i].SelectedIndex;
            Always = always.Checked;
        }
        image = chosen;
        return true;
    }
}
