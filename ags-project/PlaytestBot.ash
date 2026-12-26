// Isolated in-engine playtest bridge (inert unless $SAVEGAMEDIR$/playtest_script.txt exists)
import void Playtest_Init();
import void Playtest_Tick();
import bool Playtest_IsActive();
