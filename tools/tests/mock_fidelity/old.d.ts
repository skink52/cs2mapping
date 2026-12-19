// Fixture for tools/tests/test_dts_check.py: an "older" typings file.
declare module "cs_script/point_script" {
    interface IGameRules
    {
        /** Get if the game is currently in a Warmup period. */
        IsWarmupPeriod(): boolean;
        /** Get the number of rounds played in the current game. */
        GetRoundsPlayed(): number;
        /** @deprecated gone soon */
        OldCall(): void;
    }

    export enum CSRoundEndReason {
        DRAW,
        CTS_WIN,
    }
}
