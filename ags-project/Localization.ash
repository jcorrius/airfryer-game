// Localization header — 4-language runtime lookup & settings persistence
import LanguageId gCurrentLanguage;
import bool gLanguageChosen;
import int gTextSpeedMode; // 0=Slow, 1=Normal, 2=Fast, 3=Click
import int gMusicVolume;   // 0, 25, 50, 75, 100
import int gSfxVolume;     // 0, 25, 50, 75, 100
import int gEndingsMask;   // bit 0 = Final A, bit 1 = Final B

import String L(LocaleKey key);
import void SetLanguage(LanguageId lang);
import void ApplyUserSettings();
import void LoadLanguageSetting();
import void SaveLanguageSetting();
import void RecordEndingUnlocked(int endingBit);
import String GetVerbLabel(int verbId);
import void RefreshLocalizedUI();
