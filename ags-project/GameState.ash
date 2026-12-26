// Global game state machine — mirrors the GDD JSON state tree in strongly typed English AGS code

enum AirfryerState {
  eAirfryerOffUnplugged = 0,
  eAirfryerIdleRedEye = 1,
  eAirfryerCookingLoud = 2,
  eAirfryerOpenTrap = 3,
  eAirfryerOverdriveSauna = 4,
  eAirfryerDestroyed = 5,
  eAirfryerPossessedCyborg = 6
};

enum CharacterId {
  eCharAdria = 0,
  eCharEliott = 1
};

enum EndingId {
  eEndingNone = 0,
  eEndingClassicA = 1,
  eEndingCyborgB = 2
};

struct GameFlags {
  bool introDone;
  bool manualRead;
  bool croquettesCooked;
  bool eyebrowBurned;
  bool airfryerUnpluggedAfterMeal;
  bool toysTaken;
  bool toysFused;
  bool cockroachSeen;
  bool cockroachHunted;
  bool airfryerCarried;
  bool airfryerOnTerrace;
  bool terraceDoorLocked;
  bool airfryerReturned;
  bool wallapopPhotoTaken;
  bool doorLockedRedHot;
  bool eliottTrapped;
  bool eliottRescued;
  bool waterShockDone;
  bool potFilledWithWater;
  bool wallapopReviewSent;
  bool sobrassadaTriggered;
  EndingId endingUnlocked;
};

import int gAct;
import CharacterId gActiveCharacter;
import int gKitchenTemp;
import AirfryerState gAirfryerState;
import GameFlags gFlags;

import bool gClothTaken;
import bool gTowelTaken;
import bool gSlipperTaken;
import bool gScrewdriverTaken;
import bool gMicTaken;
import bool gPotTaken;
import bool gCrumbsAvailable;
import bool gCharacterSwitchUnlocked;
import bool gAct3ClimaxActive;
import bool gWallapopPostCreditsMode;

import void ResetGameState();
import void SetKitchenTemp(int tempC);
import void UpdateCharacterViews();
import void UpdateCharSwitchPortraits();
import void SwitchActiveCharacter(CharacterId target);
import Character* GetActivePlayer();
import void UpdateTempHud();
import void UpdateMusicForState();
import void SayActive(LocaleKey key);
import void SayAdria(LocaleKey key);
import void SayEliott(LocaleKey key);
import void ShowBannerWithSnap(LocaleKey key, int ticks, String snapName);
import void ShowBanner(LocaleKey key, int ticks);
