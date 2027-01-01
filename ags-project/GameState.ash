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

enum ChapterId {
  eChapterAct1 = 0,
  eChapterAct2 = 1,
  eChapterAct2Night = 2,
  eChapterAct3 = 3,
  eChapterEpilogue = 4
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

import bool gAct2LivingPlayed;
import bool gAct2NightHallwayPlayed;
import bool gAct3HallwayPlayed;
import bool gAct1HallwayBeatPending;
import int gTalkBanterIdx;
import int gHintStateId;
import int gHintLevel;
import bool gAct1IntroPlayed;
import bool gAct2NightPlayed;
import bool gAct3IntroPlayed;
import bool gAct3TrapPlayed;
import bool gEpilogueIntroPlayed;
import bool gCreditsSkipRequested;
import bool gLocaleDirty;
import int gLookPartnerIdx;
import int gEpilogueTalkIdx;
import int gChickenUseIdx;
import int gComicsLeftIdx;
import int gComicsRightIdx;

import bool gDoorKitchenOpen;
import bool gDoorBedroomOpen;
import bool gDoorBathroomOpen;
import bool gDoorTerraceOpen;

import bool gFreezerOpen;
import bool gCroquettesTaken;
import bool gAirfryerPlugged;
import bool gChickenTaken;
import int gWrappedClothType;
import int gWetClothType;
import bool gFaucetRunning;
import bool gTvOn;
import int gTvChannel;
import int gCockroachX;
import int gCockroachY;
import bool gFrameStraightened;
import bool gOpenMainMenuOnRoom1;
import bool gAutoSavePending;

import ChapterId gPendingChapter;
import int gPendingTargetRoom;
import int gPendingAdriaX;
import int gPendingAdriaY;
import CharacterDirection gPendingAdriaDir;
import int gPendingEliottX;
import int gPendingEliottY;
import CharacterDirection gPendingEliottDir;
import CharacterId gPendingActiveChar;
import bool gChapterSwitchPending;

import void ResetGameState();
import void SetKitchenTemp(int tempC);
import void UpdateCharacterViews();
import void PlayAdriaAction(int loopIdx, int speed);
import void PlayEliottAction(int loopIdx, int speed);
import void PlayActivePickupAction();
import void UpdateCharSwitchPortraits();
import void SwitchActiveCharacter(CharacterId target);
import Character* GetActivePlayer();
import void UpdateTempHud();
import void UpdateMusicForState();
import void UpdateRoomAmbience();
import void SayActive(LocaleKey key);
import void SayAdria(LocaleKey key);
import void SayEliott(LocaleKey key);
import void SayDoorClosed();
import void SayDoorOpenLook();
import void HideAllGameplayUI();
import void TransitionToRoom(int targetRoom, int x, int y, CharacterDirection dir);
import void StartChapterTransition(ChapterId ch, int targetRoom, int ax, int ay, CharacterDirection adir, int ex, int ey, CharacterDirection edir, CharacterId activeChar);
import void PlayEndingVideo(String filename);
import void TriggerFinalB();
import void CleanupTransientSprites();
import void ClearHotspotHighlights();
import void ShowHotspotHighlights();
import void UpdateHotspotHighlights();
import DynamicSprite* AllocTransientSprite(int width, int height);
import void ShowTransientOverlay(int x, int y);
import void MoveTransientOverlayY(int y);
import void FlashCameraPlayfield();
import void SetTransientOverlayTransparency(int tr);
import void SafeQuitGame();
