using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Web.Script.Serialization;
using System.Xml;
using AGS.Native;
using AGS.Types;

class AgsProjectSync {
    static string AgsDir = !string.IsNullOrEmpty(Environment.GetEnvironmentVariable("AGS_DIR"))
        ? Environment.GetEnvironmentVariable("AGS_DIR")
        : @"C:\Program Files (x86)\Adventure Game Studio 3.6.3";

    static void Main(string[] args) {
        AppDomain.CurrentDomain.AssemblyResolve += (s, e) => {
            string p = Path.Combine(AgsDir, new AssemblyName(e.Name).Name + ".dll");
            return File.Exists(p) ? Assembly.LoadFrom(p) : null;
        };
        try {
            Run(args);
        } catch (Exception ex) {
            Console.Error.WriteLine("FATAL: " + ex.ToString());
            Environment.Exit(1);
        }
    }

    static Bitmap Ensure32Argb(string path) {
        using (var src = new Bitmap(path)) {
            var dst = new Bitmap(src.Width, src.Height, PixelFormat.Format32bppArgb);
            using (var g = Graphics.FromImage(dst)) {
                g.CompositingMode = System.Drawing.Drawing2D.CompositingMode.SourceCopy;
                g.DrawImage(src, 0, 0, src.Width, src.Height);
            }
            return dst;
        }
    }

    static Bitmap Ensure8bppIndexed(string path) {
        using (var src = new Bitmap(path)) {
            if (src.PixelFormat == PixelFormat.Format8bppIndexed) {
                return (Bitmap)src.Clone();
            }
            var dst = new Bitmap(src.Width, src.Height, PixelFormat.Format8bppIndexed);
            var data = dst.LockBits(new Rectangle(0, 0, dst.Width, dst.Height), ImageLockMode.WriteOnly, PixelFormat.Format8bppIndexed);
            try {
                for (int y = 0; y < dst.Height; y++) {
                    byte[] row = new byte[dst.Width];
                    for (int x = 0; x < dst.Width; x++) {
                        row[x] = src.GetPixel(x, y).R;
                    }
                    Marshal.Copy(row, 0, data.Scan0 + y * data.Stride, dst.Width);
                }
            } finally {
                dst.UnlockBits(data);
            }
            return dst;
        }
    }

    static string Esc(string s) {
        if (s == null) return "";
        return s.Replace("&", "&amp;").Replace("<", "&lt;").Replace(">", "&gt;").Replace("\"", "&quot;");
    }

    static void SetSectionInnerXml(XmlDocument doc, string xpath, string innerXml) {
        var node = doc.SelectSingleNode(xpath);
        if (node == null) throw new Exception("Missing XML node: " + xpath);
        node.InnerXml = innerXml;
    }

    static string BuildSpriteXml(int slot, int w, int h, string sourceRelWin, bool isAlpha) {
        return string.Format(
            "<Sprite Slot=\"{0}\" Width=\"{1}\" Height=\"{2}\" ColorDepth=\"32\" Resolution=\"Real\" AlphaChannel=\"{3}\">" +
            "<Source><FileName xml:space=\"preserve\">{4}</FileName><OffsetX>0</OffsetX><OffsetY>0</OffsetY>" +
            "<ImportHeight>{2}</ImportHeight><ImportWidth>{1}</ImportWidth><ImportAsTile>False</ImportAsTile>" +
            "<Frame>0</Frame><RemapToGamePalette>False</RemapToGamePalette><RemapToRoomPalette>False</RemapToRoomPalette>" +
            "<ImportMethod>LeaveAsIs</ImportMethod><TransparentColorIndex>0</TransparentColorIndex><ImportAlphaChannel>{3}</ImportAlphaChannel>" +
            "</Source></Sprite>",
            slot, w, h, isAlpha ? "True" : "False", Esc(sourceRelWin)
        );
    }

    static string BuildFontXml(int id, string name, int pointSize, bool outlined) {
        var f = new AGS.Types.Font();
        f.ID = id;
        f.Name = name;
        f.PointSize = pointSize;
        if (outlined) {
            f.OutlineStyle = FontOutlineStyle.Automatic;
            f.AutoOutlineThickness = 1;
        } else {
            f.OutlineStyle = FontOutlineStyle.None;
        }
        using (var sw = new StringWriter()) {
            using (var xw = new XmlTextWriter(sw)) {
                f.ToXml(xw);
            }
            return sw.ToString();
        }
    }

    static string BuildGuiLabel(int id, string name, int left, int top, int w, int h, int font, int color, string text, string align) {
        return string.Format(
            "<GUILabel><Clickable>False</Clickable><Enabled>True</Enabled><Font>{6}</Font>" +
            "<Height>{5}</Height><ID>{0}</ID><Left>{2}</Left><Locked>False</Locked>" +
            "<Name>{1}</Name><Text xml:space=\"preserve\">{8}</Text><TextAlignment>{9}</TextAlignment>" +
            "<TextColor>{7}</TextColor><Top>{3}</Top><Visible>True</Visible><Width>{4}</Width><ZOrder>{0}</ZOrder></GUILabel>",
            id, Esc(name), left, top, w, h, font, color, Esc(text), align
        );
    }

    static string BuildGuiButton(int id, string name, int left, int top, int w, int h, int font, int color, string text, int image, string onClick) {
        return BuildGuiButton(id, name, left, top, w, h, font, color, text, image, 0, 0, onClick);
    }

    static string BuildGuiButton(int id, string name, int left, int top, int w, int h, int font, int color, string text, int image, int hoverImage, int pushedImage, string onClick, string align = "MiddleCenter") {
        return string.Format(
            "<GUIButton><ClickAction>RunScript</ClickAction><Clickable>True</Clickable><ClipImage>False</ClipImage>" +
            "<Enabled>True</Enabled><Font>{6}</Font><Height>{5}</Height><ID>{0}</ID><Image>{9}</Image>" +
            "<Left>{2}</Left><Locked>False</Locked><MouseoverImage>{11}</MouseoverImage><Name>{1}</Name>" +
            "<NewModeNumber>0</NewModeNumber><OnClick>{10}</OnClick><PushedImage>{12}</PushedImage>" +
            "<Text xml:space=\"preserve\">{8}</Text><TextAlignment>{13}</TextAlignment>" +
            "<TextColor>{7}</TextColor><Top>{3}</Top><Visible>True</Visible><Width>{4}</Width><ZOrder>{0}</ZOrder></GUIButton>",
            id, Esc(name), left, top, w, h, font, color, Esc(text), image, Esc(onClick), hoverImage, pushedImage, align
        );
    }

    static string BuildGuiInvWindow(int id, string name, int left, int top, int w, int h, int itemW, int itemH) {
        var inv = new GUIInventory();
        inv.ID = id;
        inv.Name = name;
        inv.Left = left;
        inv.Top = top;
        inv.Width = w;
        inv.Height = h;
        inv.ItemWidth = itemW;
        inv.ItemHeight = itemH;
        inv.CharacterID = -1;
        inv.Clickable = true;
        inv.Enabled = true;
        inv.Visible = true;
        inv.ZOrder = id;
        using (var sw = new StringWriter()) {
            using (var xw = new XmlTextWriter(sw)) {
                inv.ToXml(xw);
            }
            return sw.ToString();
        }
    }

    static string BuildNormalGui(int id, string name, int left, int top, int w, int h, int bgCol, int borderCol, bool visible, string controlsXml) {
        return BuildNormalGui(id, name, left, top, w, h, bgCol, borderCol, 0, visible, controlsXml);
    }

    static string BuildNormalGui(int id, string name, int left, int top, int w, int h, int bgCol, int borderCol, int bgImage, bool visible, string controlsXml) {
        return BuildNormalGui(id, name, left, top, w, h, bgCol, borderCol, bgImage, visible, controlsXml, true);
    }

    static string BuildNormalGui(int id, string name, int left, int top, int w, int h, int bgCol, int borderCol, int bgImage, bool visible, string controlsXml, bool clickable, int zOrder = -1) {
        int zo = zOrder >= 0 ? zOrder : id;
        return string.Format(
            "<GUIMain><NormalGUI><BackgroundColor>{6}</BackgroundColor><BackgroundImage>{10}</BackgroundImage>" +
            "<BorderColor>{7}</BorderColor><Clickable>{11}</Clickable><Height>{5}</Height><ID>{0}</ID>" +
            "<Left>{2}</Left><Name>{1}</Name><OnClick /><PopupStyle>Normal</PopupStyle><PopupYPos>0</PopupYPos>" +
            "<Top>{3}</Top><Transparency>0</Transparency><Visible>{8}</Visible><Width>{4}</Width><ZOrder>{12}</ZOrder></NormalGUI>" +
            "<Controls>{9}</Controls></GUIMain>",
            id, Esc(name), left, top, w, h, bgCol, borderCol, visible ? "True" : "False", controlsXml, bgImage, clickable ? "True" : "False", zo
        );
    }

    static string BuildScriptPair(string baseName, int key) {
        return string.Format(
            "<ScriptAndHeader>" +
            "<ScriptAndHeader_Header><Script><FileName>{0}.ash</FileName><Name /><Description /><Author /><Version /><Key>{1}</Key><IsHeader>True</IsHeader></Script></ScriptAndHeader_Header>" +
            "<ScriptAndHeader_Script><Script><FileName>{0}.asc</FileName><Name /><Description /><Author /><Version /><Key>{1}</Key><IsHeader>False</IsHeader></Script></ScriptAndHeader_Script>" +
            "</ScriptAndHeader>",
            baseName, key
        );
    }

    static string BuildAudioClip(int id, int index, string scriptName, string fileName, int typeId, bool repeat) {
        return string.Format(
            "<AudioClip><BundlingType>InGameEXE</BundlingType><DefaultPriority>Inherit</DefaultPriority>" +
            "<DefaultRepeat>{5}</DefaultRepeat><DefaultVolume>-1</DefaultVolume><FileType>OGG</FileType>" +
            "<ID>{0}</ID><Index>{1}</Index><ScriptName>{2}</ScriptName>" +
            "<SourceFileName xml:space=\"preserve\">Audio\\{3}</SourceFileName><Type>{4}</Type>" +
            "<FileLastModifiedDate>2026-12-26 19:00:00Z</FileLastModifiedDate></AudioClip>",
            id, index, scriptName, Esc(fileName), typeId, repeat ? "True" : "False"
        );
    }

    static string BuildChar(int id, string scriptName, string realName, int normView, int speechView, int speechCol, int startRoom, int startX, int startY, string handler) {
        return string.Format(
            "<Character><AdjustSpeedWithScaling>False</AdjustSpeedWithScaling><AdjustVolumeWithScaling>False</AdjustVolumeWithScaling>" +
            "<AnimationDelay>4</AnimationDelay><Baseline>0</Baseline><BlinkingView>0</BlinkingView>" +
            "<BlockingRectangle>0,0,0,0</BlockingRectangle><Clickable>True</Clickable><DiagonalLoops>False</DiagonalLoops>" +
            "<ID>{0}</ID><IdleAnimationDelay>9</IdleAnimationDelay><IdleDelay>20</IdleDelay><IdleView>0</IdleView>" +
            "<MovementLinkedToAnimation>True</MovementLinkedToAnimation><MovementSpeed>4</MovementSpeed><MovementSpeedX>4</MovementSpeedX><MovementSpeedY>0</MovementSpeedY>" +
            "<NormalView>{3}</NormalView><Properties /><RealName>{2}</RealName><ScriptName>{1}</ScriptName>" +
            "<Solid>False</Solid><SpeechAnimationDelay>5</SpeechAnimationDelay><SpeechColor>{5}</SpeechColor><SpeechView>{4}</SpeechView>" +
            "<StartX>{7}</StartX><StartY>{8}</StartY><StartingRoom>{6}</StartingRoom><ThinkingView>0</ThinkingView>" +
            "<Transparency>0</Transparency><TurnBeforeWalking>True</TurnBeforeWalking><TurnWhenFacing>True</TurnWhenFacing>" +
            "<UniformMovementSpeed>True</UniformMovementSpeed><UseRoomAreaLighting>False</UseRoomAreaLighting><UseRoomAreaScaling>False</UseRoomAreaScaling>" +
            "<Interactions><ScriptModule>GlobalScript.asc</ScriptModule>" +
            "<Event Index=\"0\">{9}</Event><Event Index=\"1\">{9}</Event><Event Index=\"2\">{9}</Event>" +
            "<Event Index=\"3\">{9}</Event><Event Index=\"4\" /><Event Index=\"5\" /><Event Index=\"6\" /><Event Index=\"7\" />" +
            "</Interactions></Character>",
            id, scriptName, Esc(realName), normView, speechView, speechCol, startRoom, startX, startY, handler
        );
    }

    static string BuildCursorXml(int id, string name, int image, int hx, int hy, bool stdMode) {
        return string.Format(
            "<MouseCursor><Animate>False</Animate><AnimateOnlyOnHotspots>False</AnimateOnlyOnHotspots>" +
            "<AnimateOnlyWhenMoving>False</AnimateOnlyWhenMoving><AnimationDelay>5</AnimationDelay>" +
            "<HotspotX>{3}</HotspotX><HotspotY>{4}</HotspotY><ID>{0}</ID><Image>{2}</Image>" +
            "<Name xml:space=\"preserve\">{1}</Name><StandardMode>{5}</StandardMode><View>0</View></MouseCursor>",
            id, Esc(name), image, hx, hy, stdMode ? "True" : "False"
        );
    }

    static bool ScriptHasFunc(string scriptText, string funcName) {
        return Regex.IsMatch(scriptText, @"\bfunction\s+" + Regex.Escape(funcName) + @"\s*\(");
    }

    static void Run(string[] args) {
        if (args.Length < 2) {
            Console.WriteLine("Usage: AgsProjectSync.exe <ags-project-dir> <art-manifest.json>");
            Environment.Exit(1);
        }
        string projDir = Path.GetFullPath(args[0]);
        string repoRoot = Path.GetDirectoryName(projDir);
        string manifestPath = Path.GetFullPath(args[1]);
        Directory.SetCurrentDirectory(projDir);

        var ser = new JavaScriptSerializer();
        ser.MaxJsonLength = int.MaxValue;
        var manifest = ser.Deserialize<Dictionary<string, object>>(File.ReadAllText(manifestPath, Encoding.UTF8));

        var spritesList = (System.Collections.ArrayList)manifest["sprites"];
        var viewsList = (System.Collections.ArrayList)manifest["views"];
        var itemsList = (System.Collections.ArrayList)manifest["items"];
        var roomsList = (System.Collections.ArrayList)manifest["rooms"];
        var uiDict = (Dictionary<string, object>)manifest["ui"];

        // 1. Initialize native AGS engine with a clean 480x270 TrueColor Game
        var game = new Game();
        game.Settings.CustomResolution = new Size(480, 270);
        game.Settings.ColorDepth = GameColorDepth.TrueColor;
        game.Settings.GameName = "AIRFRYER";
        game.Settings.GameFileName = "AIRFRYER";
        game.Settings.SaveGameFolderName = "AIRFRYER";
        game.Settings.UniqueID = 545051;
        game.Settings.GameTextEncoding = "utf-8";
        game.Settings.AntiAliasFonts = false;

        var native = new NativeMethods("3.6.3.13");
        native.Initialize();
        native.NewWorkingDirSet(projDir);
        native.NewGameLoaded(game, new CompileMessages());

        // Start from a fresh empty sprite bank with slot 0 dummy
        string sprFile = Path.Combine(projDir, "acsprset.spr");
        string idxFile = Path.Combine(projDir, "sprindex.dat");

        Console.WriteLine("Importing " + spritesList.Count + " sprites into acsprset.spr...");
        var sprXmlSb = new StringBuilder();
        // Slot 0 placeholder
        sprXmlSb.Append("<Sprite Slot=\"0\" Width=\"1\" Height=\"1\" ColorDepth=\"8\" Resolution=\"Real\" AlphaChannel=\"False\">" +
                        "<Source><FileName /><OffsetX>0</OffsetX><OffsetY>0</OffsetY><ImportHeight>1</ImportHeight><ImportWidth>1</ImportWidth>" +
                        "<ImportAsTile>False</ImportAsTile><Frame>0</Frame><RemapToGamePalette>False</RemapToGamePalette>" +
                        "<RemapToRoomPalette>False</RemapToRoomPalette><ImportMethod>LeaveAsIs</ImportMethod>" +
                        "<TransparentColorIndex>0</TransparentColorIndex><ImportAlphaChannel>False</ImportAlphaChannel></Source></Sprite>");

        var spriteDims = new Dictionary<int, Size>();
        foreach (Dictionary<string, object> sdef in spritesList) {
            int slot = Convert.ToInt32(sdef["id"]);
            string rel = (string)sdef["file"];
            bool alpha = Convert.ToBoolean(sdef["alpha"]);
            string fullPath = Path.Combine(repoRoot, rel.Replace('/', Path.DirectorySeparatorChar));
            using (var bmp = Ensure32Argb(fullPath)) {
                spriteDims[slot] = new Size(bmp.Width, bmp.Height);
                if (native.DoesSpriteExist(slot)) {
                    var existing = new Sprite(slot, bmp.Width, bmp.Height, 32, SpriteImportResolution.Real, alpha);
                    native.ReplaceSpriteWithBitmap(existing, bmp, 0, -1, false, false, alpha);
                } else {
                    var added = native.AddSpriteFromBitmap(bmp, 0, -1, false, false, alpha);
                    if (added.Number != slot) {
                        native.ChangeSpriteNumber(added, slot);
                    }
                }
                string relWin = "..\\" + rel.Replace('/', '\\');
                sprXmlSb.Append(BuildSpriteXml(slot, bmp.Width, bmp.Height, relWin, alpha));
            }
        }
        // Flush sprite bank cleanly via SaveGame
        native.SaveGame(game);
        Console.WriteLine("Sprite bank saved! (" + new FileInfo(sprFile).Length + " bytes)");

        // 2. Patch Game.agf XML cleanly with all project definitions
        string agfPath = Path.Combine(projDir, "Game.agf");
        var doc = new XmlDocument();
        doc.PreserveWhitespace = true;
        doc.Load(agfPath);

        // Settings tweaks
        var sRes = doc.SelectSingleNode("//Settings/CustomResolution");
        if (sRes != null) sRes.InnerText = "480,270";
        var sName = doc.SelectSingleNode("//Settings/GameName");
        if (sName != null) sName.InnerText = "AIRFRYER";
        var sFile = doc.SelectSingleNode("//Settings/GameFileName");
        if (sFile != null) sFile.InnerText = "AIRFRYER";
        var sSave = doc.SelectSingleNode("//Settings/SaveGameFolderName");
        if (sSave != null) sSave.InnerText = "AIRFRYER";
        var sTitle = doc.SelectSingleNode("//RuntimeSetup/TitleText");
        if (sTitle != null) sTitle.InnerText = "AIRFRYER Setup";
        var sBuild = doc.SelectSingleNode("//Settings/BuildTargets");
        if (sBuild != null) sBuild.InnerText = "Windows";
        var sAttach = doc.SelectSingleNode("//Settings/AttachDataToExe");
        if (sAttach != null) sAttach.InnerText = "True";
        var sInvClick = doc.SelectSingleNode("//Settings/HandleInvClicksInScript");
        if (sInvClick != null) sInvClick.InnerText = "True";
        var sInvCur = doc.SelectSingleNode("//Settings/InventoryCursors");
        if (sInvCur != null) sInvCur.InnerText = "False";
        var sSpeech = doc.SelectSingleNode("//Settings/SpeechStyle");
        if (sSpeech != null) sSpeech.InnerText = "Lucasarts";
        var sEnc = doc.SelectSingleNode("//Settings/GameTextEncoding");
        if (sEnc != null) sEnc.InnerText = "utf-8";
        var sAA = doc.SelectSingleNode("//Settings/AntiAliasFonts");
        if (sAA != null) sAA.InnerText = "False";
        var sGuiLeft = doc.SelectSingleNode("//Settings/GUIHandleOnlyLeftMouseButton");
        if (sGuiLeft != null) sGuiLeft.InnerText = "True";
        var sMusicMaxCh = doc.SelectSingleNode("//AudioClipTypes/AudioClipType[TypeID='2']/MaxChannels");
        if (sMusicMaxCh != null) sMusicMaxCh.InnerText = "2";
        var sMusicBackCompat = doc.SelectSingleNode("//AudioClipTypes/AudioClipType[TypeID='2']/BackwardsCompatibilityType");
        if (sMusicBackCompat != null) sMusicBackCompat.InnerText = "False";
        var sMusicSpeechDuck = doc.SelectSingleNode("//AudioClipTypes/AudioClipType[TypeID='2']/VolumeReductionWhileSpeechPlaying");
        if (sMusicSpeechDuck != null) sMusicSpeechDuck.InnerText = "0";
        var sSaveShots = doc.SelectSingleNode("//Settings/SaveScreenshots");
        if (sSaveShots != null) sSaveShots.InnerText = "True";

        // Sync single-source VERSION file into Game.agf metadata & menu labels
        string verFile = Path.Combine(repoRoot, "VERSION");
        string rawVer = File.Exists(verFile) ? File.ReadAllText(verFile, Encoding.UTF8).Trim() : "0.1.0";
        if (rawVer.Length == 0) rawVer = "0.1.0";
        string verNoV = rawVer.StartsWith("v", StringComparison.OrdinalIgnoreCase) ? rawVer.Substring(1) : rawVer;
        string[] vParts = verNoV.Split('.');
        string verFourPart = vParts.Length >= 4 ? verNoV : (vParts.Length == 3 ? verNoV + ".0" : verNoV + ".0.0");
        string verDisplay = "v" + verNoV;
        var sVer = doc.SelectSingleNode("//Settings/Version");
        if (sVer != null) sVer.InnerText = verFourPart;

        // PropertyDefinition "label" (Text) serialized via native AGS.Types.CustomPropertySchema
        var propSchema = new CustomPropertySchema();
        var labelProp = new CustomPropertySchemaItem();
        labelProp.Name = "label";
        labelProp.Description = "Localized label";
        labelProp.Type = CustomPropertyType.Text;
        labelProp.DefaultValue = "";
        propSchema.PropertyDefinitions.Add(labelProp);
        using (var sw = new StringWriter()) {
            using (var xw = new XmlTextWriter(sw)) {
                propSchema.ToXml(xw);
            }
            var tmpDoc = new XmlDocument();
            tmpDoc.LoadXml(sw.ToString());
            SetSectionInnerXml(doc, "//Game/PropertyDefinitions", tmpDoc.DocumentElement.InnerXml);
        }

        // Fonts (0=UI 9pt clean, 1=Dialogue 10pt bold+outline, 2=Title 12pt bold+outline, 3=Console 8pt bold+outline)
        SetSectionInnerXml(doc, "//Game/Fonts",
            BuildFontXml(0, "Font 0", 9, false) +
            BuildFontXml(1, "Font 1", 10, true) +
            BuildFontXml(2, "Font 2", 12, true) +
            BuildFontXml(3, "Font 3", 8, true));

        // Sprites XML
        SetSectionInnerXml(doc, "//Game/Sprites",
            "<SpriteFolder Name=\"Main\"><SubFolders /><Sprites>" + sprXmlSb.ToString() + "</Sprites></SpriteFolder>");

        // Views XML
        var viewsSb = new StringBuilder();
        int viewId = 1;
        foreach (Dictionary<string, object> vdef in viewsList) {
            string vname = (string)vdef["name"];
            var loops = (System.Collections.ArrayList)vdef["loops"];
            var loopsSb = new StringBuilder();
            for (int li = 0; li < loops.Count; li++) {
                var frames = (System.Collections.ArrayList)loops[li];
                var frSb = new StringBuilder();
                for (int fi = 0; fi < frames.Count; fi++) {
                    int sid = Convert.ToInt32(frames[fi]);
                    frSb.Append(string.Format(
                        "<ViewFrame><Delay>0</Delay><Flipped>False</Flipped><ID>{0}</ID><Image>{1}</Image><Sound>0</Sound></ViewFrame>",
                        fi, sid));
                }
                loopsSb.Append(string.Format(
                    "<ViewLoop><ID>{0}</ID><RunNextLoop>False</RunNextLoop><Frames>{1}</Frames></ViewLoop>",
                    li, frSb.ToString()));
            }
            viewsSb.Append(string.Format(
                "<View><ID>{0}</ID><Name>{1}</Name><Loops>{2}</Loops></View>",
                viewId, Esc(vname), loopsSb.ToString()));
            viewId++;
        }
        SetSectionInnerXml(doc, "//Game/Views",
            "<ViewFolder Name=\"Default\"><SubFolders /><Views>" + viewsSb.ToString() + "</Views></ViewFolder>");

        // Cursors (all 10 modes assigned visible sprites & exact click hotspots!)
        int curNorm = Convert.ToInt32(uiDict["cursorNormal"]);
        int curPtr = Convert.ToInt32(uiDict["cursorPointer"]);
        SetSectionInnerXml(doc, "//Game/Cursors",
            BuildCursorXml(0, "Walk to",   curNorm, 7, 7, true) +
            BuildCursorXml(1, "Look at",   curNorm, 7, 7, true) +
            BuildCursorXml(2, "Interact",  curNorm, 7, 7, true) +
            BuildCursorXml(3, "Talk to",   curNorm, 7, 7, true) +
            BuildCursorXml(4, "Use inv",   curNorm, 7, 7, false) +
            BuildCursorXml(5, "Pick up",   curNorm, 7, 7, false) +
            BuildCursorXml(6, "Pointer",   curPtr,  1, 1, false) +
            BuildCursorXml(7, "Wait",      curNorm, 7, 7, false) +
            BuildCursorXml(8, "Usermode1", curNorm, 7, 7, false) +
            BuildCursorXml(9, "Usermode2", curNorm, 7, 7, false));

        // Characters (cAdria=0, cEliott=1)
        SetSectionInnerXml(doc, "//Game/Characters",
            "<CharacterFolder Name=\"Main\"><SubFolders /><Characters>" +
            BuildChar(0, "cAdria", "ADRIÀ", 1, 2, 11, 1, 210, 152, "cAdria_AnyClick") +
            BuildChar(1, "cEliott", "ELIOTT", 5, 6, 14, 3, 128, 158, "cEliott_AnyClick") +
            "</Characters></CharacterFolder>");

        // Inventory Items
        var invSb = new StringBuilder();
        int itemId = 1;
        foreach (Dictionary<string, object> idef in itemsList) {
            string sname = (string)idef["scriptName"];
            string key = (string)idef["key"];
            int sid = Convert.ToInt32(idef["spriteId"]);
            invSb.Append(string.Format(
                "<InventoryItem><CursorImage>{2}</CursorImage><Description xml:space=\"preserve\">{1}</Description>" +
                "<HotspotX>16</HotspotX><HotspotY>12</HotspotY><ID>{0}</ID><Image>{2}</Image><Name>{3}</Name>" +
                "<PlayerStartsWithItem>False</PlayerStartsWithItem><Properties />" +
                "<Interactions><Event Index=\"0\" /><Event Index=\"1\" /><Event Index=\"2\" /><Event Index=\"3\" /><Event Index=\"4\" /></Interactions>" +
                "</InventoryItem>",
                itemId, Esc(key), sid, sname));
            itemId++;
        }
        SetSectionInnerXml(doc, "//Game/InventoryItems",
            "<InventoryItemFolder Name=\"Main\"><SubFolders /><InventoryItems>" + invSb.ToString() + "</InventoryItems></InventoryItemFolder>");

        // Audio Clips (7 Music + 4 Ambient + 29 SFX)
        var musicDefs = new[] {
            new { name = "aBgmCalm", file = "bgm_palma_calm.ogg" },
            new { name = "aBgmSuspense", file = "bgm_suspense_low.ogg" },
            new { name = "aBgmHeat", file = "bgm_heat_rising.ogg" },
            new { name = "aBgmOverdrive", file = "bgm_overdrive_sauna.ogg" },
            new { name = "aBgmCredits", file = "bgm_credits_synth.ogg" },
        };
        var sfxDefs = new[] {
            new { name = "aSfxClac", file = "sfx_clac.ogg" },
            new { name = "aSfxPffft", file = "sfx_pffft_xsss.ogg" },
            new { name = "aSfxPing", file = "sfx_ping.ogg" },
            new { name = "aSfxFanHum", file = "sfx_fan_hum.ogg" },
            new { name = "aSfxBreathing", file = "sfx_breathing.ogg" },
            new { name = "aSfxBirds", file = "sfx_birds_palma.ogg" },
            new { name = "aSfxDrill", file = "sfx_drill.ogg" },
            new { name = "aSfxSizzle", file = "sfx_eyebrow_sizzle.ogg" },
            new { name = "aSfxGrowl", file = "sfx_stomach_growl.ogg" },
            new { name = "aSfxDoorSlam", file = "sfx_door_slam.ogg" },
            new { name = "aSfxCracXsss", file = "sfx_crac_xsss.ogg" },
            new { name = "aSfxClang", file = "sfx_clang.ogg" },
            new { name = "aSfxWallapopDing", file = "sfx_wallapop_ding.ogg" },
            new { name = "aSfxUiClick", file = "sfx_ui_click.ogg" },
            new { name = "aSfxDoorOpen", file = "sfx_door_open.ogg" },
            new { name = "aSfxDoorClose", file = "sfx_door_close.ogg" },
            new { name = "aSfxDoorSlide", file = "sfx_door_slide.ogg" },
            new { name = "aSfxFaucetWater", file = "sfx_faucet_water.ogg" },
            new { name = "aSfxTvStatic", file = "sfx_tv_static.ogg" },
            new { name = "aSfxPixiesRiff", file = "sfx_pixies_riff.ogg" },
            new { name = "aSfxPlushSqueak", file = "sfx_plush_squeak.ogg" },
            new { name = "aSfxHeatTick", file = "sfx_heat_tick.ogg" },
        };
        var ambDefs = new[] {
            new { name = "aAmbTerraceDay", file = "sfx_amb_terrace_day.ogg" },
            new { name = "aAmbTerraceNight", file = "sfx_amb_terrace_night.ogg" },
            new { name = "aAmbKitchenFridge", file = "sfx_amb_kitchen_fridge.ogg" },
            new { name = "aAmbHallwayClock", file = "sfx_amb_hallway_clock.ogg" },
        };
        var sfxDefs2 = new[] {
            new { name = "aSfxFootstepTile", file = "sfx_footstep_tile.ogg" },
            new { name = "aSfxFootstepWood", file = "sfx_footstep_wood.ogg" },
            new { name = "aSfxFreezerPop", file = "sfx_freezer_pop.ogg" },
            new { name = "aSfxPickup", file = "sfx_pickup.ogg" },
            new { name = "aSfxPirateSting", file = "sfx_pirate_sting.ogg" },
        };
        var musicDefs2 = new[] {
            new { name = "aBgmTitle", file = "bgm_main_title.ogg" },
            new { name = "aBgmMischief", file = "bgm_act2_mischief.ogg" },
        };
        var sfxDefs3 = new[] {
            new { name = "aSfxFootstepTile2", file = "sfx_footstep_tile_2.ogg" },
            new { name = "aSfxFootstepWood2", file = "sfx_footstep_wood_2.ogg" },
        };
        var musSb = new StringBuilder();
        var sfxSb = new StringBuilder();
        var ambSb = new StringBuilder();
        int audioId = 0;
        foreach (var m in musicDefs) { musSb.Append(BuildAudioClip(audioId, audioId + 1, m.name, m.file, 2, true)); audioId++; }
        foreach (var s in sfxDefs) { sfxSb.Append(BuildAudioClip(audioId, audioId + 1, s.name, s.file, 3, false)); audioId++; }
        foreach (var a in ambDefs) { ambSb.Append(BuildAudioClip(audioId, audioId + 1, a.name, a.file, 1, true)); audioId++; }
        foreach (var s in sfxDefs2) { sfxSb.Append(BuildAudioClip(audioId, audioId + 1, s.name, s.file, 3, false)); audioId++; }
        foreach (var m in musicDefs2) { musSb.Append(BuildAudioClip(audioId, audioId + 1, m.name, m.file, 2, true)); audioId++; }
        foreach (var s in sfxDefs3) { sfxSb.Append(BuildAudioClip(audioId, audioId + 1, s.name, s.file, 3, false)); audioId++; }
        SetSectionInnerXml(doc, "//Game/AudioClips",
            "<AudioClipFolder Name=\"Main\"><SubFolders>" +
            "<AudioClipFolder Name=\"Music\"><SubFolders /><AudioClips>" + musSb.ToString() + "</AudioClips>" +
            "<AudioClipFolder><DefaultBundlingType>InGameEXE</DefaultBundlingType><DefaultPriority>Inherit</DefaultPriority><DefaultRepeat>True</DefaultRepeat><DefaultType>2</DefaultType><DefaultVolume>100</DefaultVolume></AudioClipFolder></AudioClipFolder>" +
            "<AudioClipFolder Name=\"Sounds\"><SubFolders /><AudioClips>" + sfxSb.ToString() + "</AudioClips>" +
            "<AudioClipFolder><DefaultBundlingType>InGameEXE</DefaultBundlingType><DefaultPriority>Inherit</DefaultPriority><DefaultRepeat>False</DefaultRepeat><DefaultType>3</DefaultType><DefaultVolume>100</DefaultVolume></AudioClipFolder></AudioClipFolder>" +
            "<AudioClipFolder Name=\"Ambient\"><SubFolders /><AudioClips>" + ambSb.ToString() + "</AudioClips>" +
            "<AudioClipFolder><DefaultBundlingType>InGameEXE</DefaultBundlingType><DefaultPriority>Inherit</DefaultPriority><DefaultRepeat>True</DefaultRepeat><DefaultType>1</DefaultType><DefaultVolume>100</DefaultVolume></AudioClipFolder></AudioClipFolder>" +
            "</SubFolders><AudioClips />" +
            "<AudioClipFolder><DefaultBundlingType>InGameEXE</DefaultBundlingType><DefaultPriority>Normal</DefaultPriority><DefaultRepeat>False</DefaultRepeat><DefaultType>1</DefaultType><DefaultVolume>100</DefaultVolume></AudioClipFolder></AudioClipFolder>");

        var sIdx = doc.SelectSingleNode("//Settings/AudioIndexer");
        if (sIdx != null) sIdx.InnerText = audioId.ToString();

        // 13 GUIs (90s Brushed-Steel Appliance Console styling)
        int pAdriaOn = Convert.ToInt32(uiDict["portraitAdriaOn"]);
        int pEliottOff = Convert.ToInt32(uiDict["portraitEliottOff"]);
        int verbBarBg = Convert.ToInt32(uiDict["verbBarBg"]);
        int btnVerbIdle = Convert.ToInt32(uiDict["btnVerbIdle"]);
        int btnVerbHover = Convert.ToInt32(uiDict["btnVerbHover"]);
        int btnVerbActive = Convert.ToInt32(uiDict["btnVerbActive"]);
        int btnInvUpSpr = Convert.ToInt32(uiDict["btnInvUp"]);
        int btnInvUpHi = Convert.ToInt32(uiDict["btnInvUpHi"]);
        int btnInvDownSpr = Convert.ToInt32(uiDict["btnInvDown"]);
        int btnInvDownHi = Convert.ToInt32(uiDict["btnInvDownHi"]);
        int btnMenuSpr = Convert.ToInt32(uiDict["btnMenu"]);
        int btnMenuHi = Convert.ToInt32(uiDict["btnMenuHi"]);
        int hudTempBg = Convert.ToInt32(uiDict["hudTempBg"]);
        int pauseMenuBg = Convert.ToInt32(uiDict["pauseMenuBg"]);
        int saveLoadBg = Convert.ToInt32(uiDict["saveLoadBg"]);
        int settingsBg = Convert.ToInt32(uiDict["settingsBg"]);
        int infoOverlayBg = Convert.ToInt32(uiDict["infoOverlayBg"]);
        int manualPopupBg = Convert.ToInt32(uiDict["manualPopupBg"]);
        int menuBtnIdle = Convert.ToInt32(uiDict["menuBtnIdle"]);
        int menuBtnHover = Convert.ToInt32(uiDict["menuBtnHover"]);
        int slotBtnIdle = Convert.ToInt32(uiDict["slotBtnIdle"]);
        int slotBtnHover = Convert.ToInt32(uiDict["slotBtnHover"]);
        int wallapopBg = Convert.ToInt32(uiDict["wallapopBg"]);
        int wallaBtnSendIdle = Convert.ToInt32(uiDict["wallaBtnSendIdle"]);
        int wallaBtnSendHover = Convert.ToInt32(uiDict["wallaBtnSendHover"]);
        int wallaBtnCloseIdle = Convert.ToInt32(uiDict["wallaBtnCloseIdle"]);
        int wallaBtnCloseHover = Convert.ToInt32(uiDict["wallaBtnCloseHover"]);
        int thumbEmpty = Convert.ToInt32(uiDict["thumbEmpty"]);
        int crtScanlines = Convert.ToInt32(uiDict["crtScanlines"]);
        int talkMenuBg = Convert.ToInt32(uiDict["talkMenuBg"]);
        int talkBtnIdle = Convert.ToInt32(uiDict["talkBtnIdle"]);
        int talkBtnHover = Convert.ToInt32(uiDict["talkBtnHover"]);
        var guisSb = new StringBuilder();

        // GUI 0: gVerbBar (0,188,480,82)
        var vb = new StringBuilder();
        vb.Append(BuildGuiLabel(0, "lblActionLine", 14, 3, 452, 15, 3, 22420, "", "MiddleCenter"));
        vb.Append(BuildGuiButton(1, "btnVerbGoTo",   6,   21, 74, 17, 3, 22420, "ANAR A",   btnVerbActive, btnVerbHover, btnVerbActive, ""));
        vb.Append(BuildGuiButton(2, "btnVerbOpen",   83,  21, 74, 17, 3, 57150, "OBRIR",    btnVerbIdle,   btnVerbHover, btnVerbActive, ""));
        vb.Append(BuildGuiButton(3, "btnVerbClose",  160, 21, 74, 17, 3, 57150, "TANCAR",   btnVerbIdle,   btnVerbHover, btnVerbActive, ""));
        vb.Append(BuildGuiButton(4, "btnVerbPickUp", 6,   40, 74, 17, 3, 57150, "AGAFAR",   btnVerbIdle,   btnVerbHover, btnVerbActive, ""));
        vb.Append(BuildGuiButton(5, "btnVerbLook",   83,  40, 74, 17, 3, 57150, "MIRAR",    btnVerbIdle,   btnVerbHover, btnVerbActive, ""));
        vb.Append(BuildGuiButton(6, "btnVerbTalk",   160, 40, 74, 17, 3, 57150, "PARLAR",   btnVerbIdle,   btnVerbHover, btnVerbActive, ""));
        vb.Append(BuildGuiButton(7, "btnVerbUse",    6,   59, 74, 17, 3, 57150, "USAR",     btnVerbIdle,   btnVerbHover, btnVerbActive, ""));
        vb.Append(BuildGuiButton(8, "btnVerbGive",   83,  59, 74, 17, 3, 57150, "DONAR",    btnVerbIdle,   btnVerbHover, btnVerbActive, ""));
        vb.Append(BuildGuiButton(9, "btnVerbPull",   160, 59, 74, 17, 3, 57150, "ESTIRAR",  btnVerbIdle,   btnVerbHover, btnVerbActive, ""));
        // Offset invWindow by (+2,+2) because AGS top-left-aligns 40x24 icons inside 44x28 cells
        vb.Append(BuildGuiInvWindow(10, "invWindow", 246, 23, 176, 56, 44, 28));
        vb.Append(BuildGuiButton(11, "btnInvUp",     426, 21, 22, 26, 3, 65535, "", btnInvUpSpr,   btnInvUpHi,   btnInvUpHi,   ""));
        vb.Append(BuildGuiButton(12, "btnInvDown",   426, 49, 22, 26, 3, 65535, "", btnInvDownSpr, btnInvDownHi, btnInvDownHi, ""));
        vb.Append(BuildGuiButton(13, "btnMenu",      452, 21, 22, 54, 3, 22420, "", btnMenuSpr,    btnMenuHi,    btnMenuHi,    ""));
        guisSb.Append(BuildNormalGui(0, "gVerbBar", 0, 188, 480, 82, 0, 0, verbBarBg, false, vb.ToString()));

        // GUI 1: gCharSwitch (4,4,68,32)
        var cs = new StringBuilder();
        cs.Append(BuildGuiButton(0, "btnCharAdria",  0, 0, 28, 28, 0, 65535, "", pAdriaOn, ""));
        cs.Append(BuildGuiButton(1, "btnCharEliott", 34, 0, 28, 28, 0, 65535, "", pEliottOff, ""));
        guisSb.Append(BuildNormalGui(1, "gCharSwitch", 4, 4, 68, 32, 0, 0, false, cs.ToString()));

        // GUI 2: gHudTemp (390,4,86,18) — non-clickable HUD badge so playfield clicks pass through
        guisSb.Append(BuildNormalGui(2, "gHudTemp", 390, 4, 86, 18, 0, 0, hudTempBg, false,
            BuildGuiLabel(0, "lblTemp", 12, 1, 70, 16, 3, 64512, "TEMP 22 C", "MiddleCenter"), false));

        // GUI 3: gLangSelect (0,0,480,270)
        var ls = new StringBuilder();
        ls.Append(BuildGuiLabel(0, "lblLangTitle", 40, 72, 400, 24, 2, 22420, "TRIA IDIOMA / SELECT LANGUAGE", "MiddleCenter"));
        ls.Append(BuildGuiButton(1, "btnLangCA", 150, 102, 180, 24, 1, 65535, "CATALÀ", 0, ""));
        ls.Append(BuildGuiButton(2, "btnLangES", 150, 130, 180, 24, 1, 65535, "CASTELLANO", 0, ""));
        ls.Append(BuildGuiButton(3, "btnLangEN", 150, 158, 180, 24, 1, 65535, "ENGLISH", 0, ""));
        ls.Append(BuildGuiButton(4, "btnLangFR", 150, 186, 180, 24, 1, 65535, "FRANÇAIS", 0, ""));
        ls.Append(BuildGuiLabel(5, "lblLangVersion", 350, 242, 106, 14, 0, 48631, verDisplay, "TopRight"));
        guisSb.Append(BuildNormalGui(3, "gLangSelect", 0, 0, 480, 270, 0, 0, true, ls.ToString()));

        // GUI 4: gPauseMenu (130,38,220,194)
        var pm = new StringBuilder();
        pm.Append(BuildGuiLabel(0, "lblPauseTitle",   10, 8,   200, 20, 2, 22420, "PAUSA", "MiddleCenter"));
        pm.Append(BuildGuiButton(1, "btnResume",      20, 34,  180, 20, 0, 65535, "RESUME",   menuBtnIdle, menuBtnHover, menuBtnHover, ""));
        pm.Append(BuildGuiButton(2, "btnNewGame",     20, 58,  180, 20, 0, 65535, "NEW GAME", menuBtnIdle, menuBtnHover, menuBtnHover, ""));
        pm.Append(BuildGuiButton(3, "btnSaveMenu",    20, 82,  180, 20, 0, 65535, "SAVE",     menuBtnIdle, menuBtnHover, menuBtnHover, ""));
        pm.Append(BuildGuiButton(4, "btnLoadMenu",    20, 106, 180, 20, 0, 65535, "LOAD",     menuBtnIdle, menuBtnHover, menuBtnHover, ""));
        pm.Append(BuildGuiButton(5, "btnSettings",    20, 130, 180, 20, 0, 65535, "SETTINGS", menuBtnIdle, menuBtnHover, menuBtnHover, ""));
        pm.Append(BuildGuiButton(6, "btnQuit",        20, 154, 180, 20, 0, 64364, "QUIT",     menuBtnIdle, menuBtnHover, menuBtnHover, ""));
        pm.Append(BuildGuiLabel(7, "lblPauseVersion", 10, 176, 200, 14, 0, 48631, verDisplay, "MiddleCenter"));
        guisSb.Append(BuildNormalGui(4, "gPauseMenu", 130, 38, 220, 194, 0, 0, pauseMenuBg, false, pm.ToString()));

        // GUI 5: gSaveLoad (62,17,356,236) with 40x22 room thumbnails beside each slot
        var sl = new StringBuilder();
        sl.Append(BuildGuiLabel(0, "lblSaveTitle", 10, 8, 336, 20, 2, 22420, "SAVE / LOAD", "MiddleCenter"));
        for (int i = 1; i <= 6; i++) {
            sl.Append(BuildGuiButton(i, "btnSlot" + i, 64, 34 + i * 25, 268, 20, 0, 65535, "SLOT " + i, slotBtnIdle, slotBtnHover, slotBtnHover, ""));
        }
        sl.Append(BuildGuiButton(7, "btnSaveCancel", 118, 210, 120, 18, 0, 48631, "CANCEL", 0, ""));
        sl.Append(BuildGuiButton(8, "btnSlotAuto", 64, 34, 268, 20, 0, 22420, "AUTO", slotBtnIdle, slotBtnHover, slotBtnHover, ""));
        sl.Append(BuildGuiButton(9, "btnThumbAuto", 18, 33, 40, 22, 0, 65535, "", thumbEmpty, 0, 0, ""));
        for (int i = 1; i <= 6; i++) {
            sl.Append(BuildGuiButton(9 + i, "btnThumb" + i, 18, 33 + i * 25, 40, 22, 0, 65535, "", thumbEmpty, 0, 0, ""));
        }
        guisSb.Append(BuildNormalGui(5, "gSaveLoad", 62, 17, 356, 236, 0, 0, saveLoadBg, false, sl.ToString()));

        // GUI 6: gWallapop (110,36,260,186)
        var wp = new StringBuilder();
        wp.Append(BuildGuiLabel(0, "lblWallaTitle",  10, 8, 240, 20, 2, 22420, "WALLAPOP", "MiddleCenter"));
        wp.Append(BuildGuiLabel(1, "lblWallaPrompt", 12, 34, 236, 40, 0, 65535, "", "MiddleCenter"));
        wp.Append(BuildGuiLabel(2, "lblWallaReview", 12, 76, 236, 36, 0, 57150, "", "MiddleCenter"));
        for (int st = 1; st <= 5; st++) {
            wp.Append(BuildGuiButton(2 + st, "btnWallaStar" + st, 42 + (st - 1) * 36, 118, 30, 24, 2, 65504, "★", 0, ""));
        }
        wp.Append(BuildGuiButton(8, "btnWallaSend",  36,  152, 114, 22, 0, 65535, "SEND", wallaBtnSendIdle,  wallaBtnSendHover,  wallaBtnSendHover,  ""));
        wp.Append(BuildGuiButton(9, "btnWallaClose", 160, 152, 64,  22, 0, 64364, "X",    wallaBtnCloseIdle, wallaBtnCloseHover, wallaBtnCloseHover, ""));
        guisSb.Append(BuildNormalGui(6, "gWallapop", 110, 36, 260, 186, 0, 0, wallapopBg, false, wp.ToString()));

        // GUI 7: gSettings (90,9,300,252)
        var stg = new StringBuilder();
        stg.Append(BuildGuiLabel(0, "lblSettingsTitle", 10, 8,   280, 20, 2, 22420, "SETTINGS", "MiddleCenter"));
        stg.Append(BuildGuiButton(1, "btnSetTextSpeed",  16, 36,  268, 20, 0, 65535, "TEXT SPEED: NORMAL", slotBtnIdle, slotBtnHover, slotBtnHover, ""));
        stg.Append(BuildGuiButton(2, "btnSetMusicVol",   16, 60,  268, 20, 0, 65535, "MUSIC: 100%",        slotBtnIdle, slotBtnHover, slotBtnHover, ""));
        stg.Append(BuildGuiButton(3, "btnSetSfxVol",     16, 84,  268, 20, 0, 65535, "SFX: 100%",          slotBtnIdle, slotBtnHover, slotBtnHover, ""));
        stg.Append(BuildGuiButton(4, "btnSetDisplay",    16, 108, 268, 20, 0, 65535, "DISPLAY: WINDOWED",  slotBtnIdle, slotBtnHover, slotBtnHover, ""));
        stg.Append(BuildGuiButton(5, "btnSetLanguage",   16, 180, 268, 20, 0, 65535, "LANGUAGE: CATALÀ",   slotBtnIdle, slotBtnHover, slotBtnHover, ""));
        stg.Append(BuildGuiButton(6, "btnSettingsClose", 90, 226, 120, 18, 0, 48631, "BACK", 0, ""));
        stg.Append(BuildGuiButton(7, "btnSetCrt",        16, 132, 268, 20, 0, 65535, "CRT SCANLINES: OFF", slotBtnIdle, slotBtnHover, slotBtnHover, ""));
        stg.Append(BuildGuiButton(8, "btnSetControls",   16, 156, 268, 20, 0, 65535, "CONTROLS: CLASSIC",  slotBtnIdle, slotBtnHover, slotBtnHover, ""));
        guisSb.Append(BuildNormalGui(7, "gSettings", 90, 9, 300, 252, 0, 0, settingsBg, false, stg.ToString()));

        // GUI 8: gMainMenu (0,0,480,270, transparent over Room 1 frame 1)
        var mm = new StringBuilder();
        mm.Append(BuildGuiLabel(0, "lblMainSubtitle",  40,  54, 400, 18, 1, 65024, "THE POINT & CLICK ADVENTURE", "MiddleCenter"));
        mm.Append(BuildGuiButton(1, "btnMainNewGame",  150, 102, 180, 20, 0, 65535, "NEW GAME",  menuBtnIdle, menuBtnHover, menuBtnHover, ""));
        mm.Append(BuildGuiButton(2, "btnMainLoad",     150, 126, 180, 20, 0, 65535, "LOAD GAME", menuBtnIdle, menuBtnHover, menuBtnHover, ""));
        mm.Append(BuildGuiButton(3, "btnMainSettings", 150, 150, 180, 20, 0, 65535, "SETTINGS",  menuBtnIdle, menuBtnHover, menuBtnHover, ""));
        mm.Append(BuildGuiButton(4, "btnMainHelp",     150, 174, 180, 20, 0, 65535, "HELP",      menuBtnIdle, menuBtnHover, menuBtnHover, ""));
        mm.Append(BuildGuiButton(5, "btnMainQuit",     150, 198, 180, 20, 0, 64364, "QUIT",      menuBtnIdle, menuBtnHover, menuBtnHover, ""));
        mm.Append(BuildGuiLabel(6, "lblMainVersion",   350, 246, 116, 14, 0, 48631, verDisplay, "TopRight"));
        mm.Append(BuildGuiLabel(7, "lblMainEndings",   14,  246, 220, 14, 0, 22420, "", "TopLeft"));
        mm.Append(BuildGuiButton(8, "btnMainContinue", 150, 78,  180, 20, 0, 22420, "CONTINUE",  menuBtnIdle, menuBtnHover, menuBtnHover, ""));
        guisSb.Append(BuildNormalGui(8, "gMainMenu", 0, 0, 480, 270, 0, 0, false, mm.ToString()));

        // GUI 9: gManualPopup (80,18,320,234)
        var manGui = new StringBuilder();
        manGui.Append(BuildGuiLabel(0, "lblManualCaption", 18, 164, 284, 34, 0, 0, "", "MiddleCenter"));
        manGui.Append(BuildGuiButton(1, "btnManualClose",  70, 205, 180, 20, 0, 65535, "CLOSE", menuBtnIdle, menuBtnHover, menuBtnHover, ""));
        guisSb.Append(BuildNormalGui(9, "gManualPopup", 80, 18, 320, 234, 0, 0, manualPopupBg, false, manGui.ToString()));

        // GUI 10: gInfoOverlay (60,24,360,222 — Help & Wallapop Seller Chat)
        var infoGui = new StringBuilder();
        infoGui.Append(BuildGuiLabel(0, "lblInfoTitle",  16, 8,   328, 20, 2, 22420, "HELP", "MiddleCenter"));
        infoGui.Append(BuildGuiLabel(1, "lblInfoBody",   18, 38,  324, 148, 0, 65535, "", "TopLeft"));
        infoGui.Append(BuildGuiButton(2, "btnInfoClose", 90, 194, 180, 20, 0, 65535, "CLOSE", menuBtnIdle, menuBtnHover, menuBtnHover, ""));
        guisSb.Append(BuildNormalGui(10, "gInfoOverlay", 60, 24, 360, 222, 0, 0, infoOverlayBg, false, infoGui.ToString()));

        // GUI 11: gScanlines (0,0,480,270 — optional non-clickable CRT scanline overlay above all GUIs)
        guisSb.Append(BuildNormalGui(11, "gScanlines", 0, 0, 480, 270, 0, 0, crtScanlines, false, "", false, 99));

        // GUI 12: gTalkMenu (0,188,480,82 — classic LucasArts topic-based father-son dialogue selector)
        var tm = new StringBuilder();
        tm.Append(BuildGuiButton(0, "btnTalkOpt1", 10, 5,  460, 17, 0, 65535, "", talkBtnIdle, talkBtnHover, talkBtnHover, "", "MiddleLeft"));
        tm.Append(BuildGuiButton(1, "btnTalkOpt2", 10, 23, 460, 17, 0, 65535, "", talkBtnIdle, talkBtnHover, talkBtnHover, "", "MiddleLeft"));
        tm.Append(BuildGuiButton(2, "btnTalkOpt3", 10, 41, 460, 17, 0, 65535, "", talkBtnIdle, talkBtnHover, talkBtnHover, "", "MiddleLeft"));
        tm.Append(BuildGuiButton(3, "btnTalkOpt4", 10, 59, 460, 17, 0, 48631, "", talkBtnIdle, talkBtnHover, talkBtnHover, "", "MiddleLeft"));
        guisSb.Append(BuildNormalGui(12, "gTalkMenu", 0, 188, 480, 82, 0, 0, talkMenuBg, false, tm.ToString()));

        SetSectionInnerXml(doc, "//Game/GUIs",
            "<GUIFolder Name=\"Main\"><SubFolders /><GUIs>" + guisSb.ToString() + "</GUIs></GUIFolder>");

        // Scripts in exact dependency order (GlobalScript LAST!)
        var scriptOrder = new[] {
            "Constants", "LocaleIds", "CreditsData", "LocaleCA", "LocaleES", "LocaleEN", "LocaleFR",
            "Localization", "AudioDirector", "GameState", "CulturalGags",
            "AirfryerLogic", "Menus", "VerbUI", "PlaytestBot", "GlobalScript"
        };
        var scSb = new StringBuilder();
        int skey = 100100;
        foreach (var sname in scriptOrder) {
            scSb.Append(BuildScriptPair(sname, skey++));
        }
        SetSectionInnerXml(doc, "//Game/Scripts",
            "<ScriptFolder Name=\"Main\"><SubFolders /><ScriptAndHeaders>" + scSb.ToString() + "</ScriptAndHeaders></ScriptFolder>");

        // 3. Build all 10 Rooms (room1.crm .. room10.crm) with backgrounds, masks, hotspots, objects & interactions
        var roomsXmlSb = new StringBuilder();
        foreach (Dictionary<string, object> rdef in roomsList) {
            int rnum = Convert.ToInt32(rdef["number"]);
            string rname = (string)rdef["name"];
            bool showPlayer = Convert.ToBoolean(rdef["showPlayer"]);
            var bgs = (System.Collections.ArrayList)rdef["bgs"];
            var hsDefs = (System.Collections.ArrayList)rdef["hotspotDefs"];
            var objDefs = (System.Collections.ArrayList)rdef["objects"];

            string rAscPath = Path.Combine(projDir, "room" + rnum + ".asc");
            string rAscText = File.Exists(rAscPath) ? File.ReadAllText(rAscPath, Encoding.UTF8) : "";

            var unloaded = new UnloadedRoom(rnum);
            unloaded.Description = rname;

            var baseRoom = new Room(rnum);
            baseRoom.GameID = 545051;
            baseRoom.Width = 480;
            baseRoom.Height = 270;
            baseRoom.ColorDepth = 32;
            baseRoom.Resolution = RoomResolution.LowRes;
            baseRoom.MaskResolution = 1;
            baseRoom.LeftEdgeX = 0;
            baseRoom.RightEdgeX = 480;
            baseRoom.TopEdgeY = 0;
            baseRoom.BottomEdgeY = 270;
            baseRoom.BackgroundCount = bgs.Count;
            baseRoom.ShowPlayerCharacter = showPlayer;
            native.SaveDefaultRoomFile(baseRoom);

            var room = native.LoadRoomForEditing(unloaded, Encoding.UTF8);
            room.Width = 480;
            room.Height = 270;
            room.ColorDepth = 32;
            room.RightEdgeX = 480;
            room.BottomEdgeY = 270;
            room.ShowPlayerCharacter = showPlayer;
            room.BackgroundCount = bgs.Count;

            // Import background frames
            for (int bi = 0; bi < bgs.Count; bi++) {
                string bgPath = Path.Combine(repoRoot, ((string)bgs[bi]).Replace('/', Path.DirectorySeparatorChar));
                using (var bgBmp = Ensure32Argb(bgPath)) {
                    native.ImportBackground(room, bi, bgBmp, true, false);
                }
            }

            // Import 4 8-bit indexed masks
            var maskSpecs = new[] {
                new { key = "walk", type = RoomAreaMaskType.WalkableAreas },
                new { key = "walkbehind", type = RoomAreaMaskType.WalkBehinds },
                new { key = "hotspots", type = RoomAreaMaskType.Hotspots },
                new { key = "regions", type = RoomAreaMaskType.Regions },
            };
            foreach (var ms in maskSpecs) {
                string mp = Path.Combine(repoRoot, ((string)rdef[ms.key]).Replace('/', Path.DirectorySeparatorChar));
                using (var mbmp = Ensure8bppIndexed(mp)) {
                    native.ImportAreaMask(room, ms.type, mbmp);
                }
            }

            // Apply walk-behind depth baselines (furniture Y-occlusion)
            if (rdef.ContainsKey("walkBehindBaselines") && rdef["walkBehindBaselines"] != null) {
                var wbDict = (Dictionary<string, object>)rdef["walkBehindBaselines"];
                foreach (var kv in wbDict) {
                    int wbId = Convert.ToInt32(kv.Key);
                    int baseline = Convert.ToInt32(kv.Value);
                    if (wbId >= 0 && wbId < room.WalkBehinds.Count) {
                        room.WalkBehinds[wbId].Baseline = baseline;
                    }
                }
            }

            // Wire Room Interactions using exact AGS function suffixes (no leading underscore!)
            if (ScriptHasFunc(rAscText, "room_Load")) room.Interactions.SetScriptFunctionNameForInteractionSuffix("Load", "room_Load");
            if (ScriptHasFunc(rAscText, "room_RepExec")) room.Interactions.SetScriptFunctionNameForInteractionSuffix("RepExec", "room_RepExec");
            if (ScriptHasFunc(rAscText, "room_AfterFadeIn")) room.Interactions.SetScriptFunctionNameForInteractionSuffix("AfterFadeIn", "room_AfterFadeIn");
            if (ScriptHasFunc(rAscText, "room_Leave")) room.Interactions.SetScriptFunctionNameForInteractionSuffix("Leave", "room_Leave");

            // Wire Hotspots
            foreach (Dictionary<string, object> hd in hsDefs) {
                int hid = Convert.ToInt32(hd["id"]);
                string hname = (string)hd["name"];
                int wx = Convert.ToInt32(hd["walkX"]);
                int wy = Convert.ToInt32(hd["walkY"]);
                if (hid < room.Hotspots.Count) {
                    var hs = room.Hotspots[hid];
                    hs.Name = hname;
                    hs.Description = hname;
                    hs.WalkToPoint = new Point(wx, wy);
                    string anyFn = hname + "_AnyClick";
                    string useFn = hname + "_UseInv";
                    if (ScriptHasFunc(rAscText, anyFn)) {
                        foreach (var suf in hs.Interactions.FunctionSuffixes) {
                            if (suf == "Look" || suf == "Interact" || suf == "Talk" || suf == "PickUp")
                                hs.Interactions.SetScriptFunctionNameForInteractionSuffix(suf, anyFn);
                        }
                    }
                    if (ScriptHasFunc(rAscText, useFn)) {
                        hs.Interactions.SetScriptFunctionNameForInteractionSuffix("UseInv", useFn);
                    } else if (ScriptHasFunc(rAscText, anyFn)) {
                        hs.Interactions.SetScriptFunctionNameForInteractionSuffix("UseInv", anyFn);
                    }
                }
            }

            // Wire Objects
            room.Objects.Clear();
            int oid = 0;
            foreach (Dictionary<string, object> od in objDefs) {
                var ro = new RoomObject(null);
                ro.ID = oid++;
                ro.Name = (string)od["name"];
                ro.Description = ro.Name;
                ro.StartX = Convert.ToInt32(od["x"]);
                ro.StartY = Convert.ToInt32(od["y"]);
                ro.Image = Convert.ToInt32(od["sprite"]);
                ro.Visible = Convert.ToBoolean(od["visible"]);
                ro.Clickable = Convert.ToBoolean(od["clickable"]);
                ro.Solid = false;
                ro.UseRoomAreaLighting = false;
                ro.UseRoomAreaScaling = false;
                string anyFn = ro.Name + "_AnyClick";
                string useFn = ro.Name + "_UseInv";
                if (ScriptHasFunc(rAscText, anyFn)) {
                    foreach (var suf in ro.Interactions.FunctionSuffixes) {
                        if (suf == "Look" || suf == "Interact" || suf == "Talk" || suf == "PickUp")
                            ro.Interactions.SetScriptFunctionNameForInteractionSuffix(suf, anyFn);
                    }
                }
                if (ScriptHasFunc(rAscText, useFn)) {
                    ro.Interactions.SetScriptFunctionNameForInteractionSuffix("UseInv", useFn);
                } else if (ScriptHasFunc(rAscText, anyFn)) {
                    ro.Interactions.SetScriptFunctionNameForInteractionSuffix("UseInv", anyFn);
                }
                room.Objects.Add(ro);
            }

            native.SaveRoomFile(room);
            native.UnloadRoom(room);
            roomsXmlSb.Append(string.Format(
                "<UnloadedRoom><Description xml:space=\"preserve\">{1}</Description><Number>{0}</Number></UnloadedRoom>",
                rnum, Esc(rname)));
            Console.WriteLine("  [room] room" + rnum + ".crm (" + rname + ", " + bgs.Count + " bg, " + hsDefs.Count + " hotspots, " + objDefs.Count + " objects)");
        }
        SetSectionInnerXml(doc, "//Game/Rooms",
            "<UnloadedRoomFolder Name=\"Main\"><SubFolders /><UnloadedRooms>" + roomsXmlSb.ToString() + "</UnloadedRooms></UnloadedRoomFolder>");

        doc.Save(agfPath);
        native.Shutdown();
        Console.WriteLine("AgsProjectSync complete! Synced Game.agf, acsprset.spr, and all 10 rooms.");
    }
}
