// build.mjs: the same build as tools/build.mjs (CONTRACT.md section 1), from the lab's root.  node build.mjs [--auto N] [--check]
import { main } from './tools/build.mjs';
main(process.argv.slice(2));
