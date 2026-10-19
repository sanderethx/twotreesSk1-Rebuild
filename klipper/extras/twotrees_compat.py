# TwoTrees SK1 compatibility for upstream Klipper
#
# Re-creates, without editing Klipper's own files, the behaviour that the
# TwoTrees/Makerbase screen client (mksclient) depends on. The stock firmware
# shipped these as edits to klippy/ (see docs/twotrees-diff.md):
#
#   - "MKS run M109" / "MKS M109 complete" around M109 (screen waits on it)
#   - K109: alias of M109 (sent by the screen)
#   - "Klipper state: Homing failed" when G28 fails (screen shows an alert)
#   - "MKS count=N" for every probe point (screen auto-level progress)
#   - z_tilt status field "error" (screen shows the probed range)
#   - MKS28: move the probe to the current nozzle XY
#   - multi-MCU homing trsync timeout 0.025 -> 0.05 (toolhead on 250k UART)
#
# Config:
#   [twotrees_compat]
#   #trsync_timeout: 0.05
#
# This file may be distributed under the terms of the GNU GPLv3 license.
import logging
import mcu


class TwoTreesCompat:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.gcode = self.printer.lookup_object('gcode')
        self.trsync_timeout = config.getfloat('trsync_timeout', 0.05,
                                              minval=0.025, maxval=0.250)
        mcu.TRSYNC_TIMEOUT = self.trsync_timeout
        self._patch_probe_points()
        self._patch_z_tilt()
        self.gcode.register_command('MKS28', self.cmd_MKS28,
                                    desc=self.cmd_MKS28_help)
        self.printer.register_event_handler('klippy:connect',
                                            self._handle_connect)

    def _handle_connect(self):
        # Wrap after every module registered its own handlers
        m109 = self._wrap('M109', self._m109_wrapper)
        if m109 is not None:
            self.gcode.register_command('K109', m109)
        self._wrap('G28', self._g28_wrapper)

    def _wrap(self, cmd, factory):
        orig = self.gcode.register_command(cmd, None)
        if orig is None:
            logging.warning("twotrees_compat: %s not registered", cmd)
            return None
        wrapped = factory(orig)
        self.gcode.register_command(cmd, wrapped)
        return wrapped

    def _m109_wrapper(self, orig):
        def cmd(gcmd):
            self.gcode.respond_info("MKS run M109")
            orig(gcmd)
            self.gcode.respond_info("MKS M109 complete")
        return cmd

    def _g28_wrapper(self, orig):
        def cmd(gcmd):
            try:
                orig(gcmd)
            except self.printer.command_error:
                if not self.printer.is_shutdown():
                    self.gcode._respond_state("Homing failed")
                raise
        return cmd

    cmd_MKS28_help = "Move the probe to the current nozzle XY position"
    def cmd_MKS28(self, gcmd):
        probe = self.printer.lookup_object('probe')
        x_offset, y_offset = probe.get_offsets()[:2]
        toolhead = self.printer.lookup_object('toolhead')
        pos = toolhead.get_position()
        pos[0] -= x_offset
        pos[1] -= y_offset
        speed = gcmd.get_float('SPEED', 50., above=0.)
        toolhead.manual_move(pos[:3], speed)

    def _patch_probe_points(self):
        from extras import probe
        helper = probe.ProbePointsHelper
        if getattr(helper, '_twotrees_patched', False):
            return
        orig_move_next = helper._move_next
        orig_invoke = helper._invoke_callback
        def _move_next(self, probe_num):
            self.gcode.respond_info("MKS count=%d" % (probe_num,))
            return orig_move_next(self, probe_num)
        def _invoke_callback(self, results):
            self.gcode.respond_info("MKS count=%d" % (len(self.probe_points),))
            return orig_invoke(self, results)
        helper._move_next = _move_next
        helper._invoke_callback = _invoke_callback
        helper._twotrees_patched = True

    def _patch_z_tilt(self):
        from extras import z_tilt
        if getattr(z_tilt.ZTilt, '_twotrees_patched', False):
            return
        orig_check = z_tilt.RetryHelper.check_retry
        orig_status = z_tilt.ZTilt.get_status
        def check_retry(self, z_positions):
            self.error = round(max(z_positions) - min(z_positions), 6)
            return orig_check(self, z_positions)
        def get_status(self, eventtime):
            status = dict(orig_status(self, eventtime))
            status['error'] = getattr(self.retry_helper, 'error', 0.)
            return status
        z_tilt.RetryHelper.check_retry = check_retry
        z_tilt.ZTilt.get_status = get_status
        z_tilt.ZTilt._twotrees_patched = True


def load_config(config):
    return TwoTreesCompat(config)
