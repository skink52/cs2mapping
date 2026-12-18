# create/serverplugins: CounterStrikeSharp server plugins

Reference plugins for CS2 community servers (CounterStrikeSharp). Each folder has its source, a `.csproj` and a README; build with
`dotnet build -c Release` (.NET SDK matching the server's CSS) and copy the dll to `addons/counterstrikesharp/plugins/<Name>/`.

| Plugin | What it does |
|---|---|
| [ClothCrashGuard](ClothCrashGuard/README.md) | Stops the CS2 client crash caused by setting a model with cloth (jiggle) bones on a dead player: holds those model changes until the player respawns. Case report, tests and results ([TESTING.md](ClothCrashGuard/TESTING.md)). Meant as a basis for servers' own model plugins. |
