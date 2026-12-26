// Localization header — 4-language runtime lookup & settings persistence
import LanguageId gCurrentLanguage;
import bool gLanguageChosen;

import String L(LocaleKey key);
import void SetLanguage(LanguageId lang);
import void LoadLanguageSetting();
import void SaveLanguageSetting();
import String GetVerbLabel(int verbId);
import void RefreshLocalizedUI();
