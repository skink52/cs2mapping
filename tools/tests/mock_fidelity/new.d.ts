// Fixture for tools/tests/test_dts_check.py: a "newer" typings file.
declare module "cs_script/point_script" {
    interface IGameRules
    {
        /** Get if the game is currently in a Warmup period (reworded). */
        IsWarmupPeriod(): boolean;
        /** Get the number of rounds played in the current game. */
        GetRoundsPlayed(includeDraws?: boolean): number;
        /** Terminate the current round. */
        TerminateRound(reason: CSRoundEndReason, delay?: number): void;
    }

    export enum CSRoundEndReason {
        DRAW,
        CTS_WIN,
        TERRORISTS_WIN,
    }
}
