// SPDX-License-Identifier: GPL-3.0-or-later
import { probe } from '../lib/runtimeProbe.js';

export default async function gtaRuntimeCapabilities(input) {
  return probe(input);
}
