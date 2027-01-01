// Localization header — 4-language runtime lookup & settings persistence
import LanguageId gCurrentLanguage;
import bool gLanguageChosen;
import int gTextSpeedMode; // 0=Slow, 1=Normal, 2=Fast, 3=Click
import int gMusicVolume;   // 0, 25, 50, 75, 100
import int gSfxVolume;     // 0, 25, 50, 75, 100
import int gEndingsMask;   // bit 0 = Final A, bit 1 = Final B
import int gWindowedMode;  // -1=unset, 0=fullscreen, 1=windowed
import int gLastSaveSlot;  // 0=none, 1..7=last saved slot
import int gCrtScanlines;  // 0=off, 1=on
import int gSmartClick;    // 0=classic 9-verb, 1=smart single-click

import String L(LocaleKey key);
import void SetLanguage(LanguageId lang);
import void ApplyUserSettings();
import void LoadLanguageSetting();
import void SaveLanguageSetting();
import void RecordLastSaveSlot(int slot);
import int GetContinueSaveSlot();
import void RecordEndingUnlocked(int endingBit);
import String GetVerbLabel(int verbId);
import void RefreshLocalizedUI();
