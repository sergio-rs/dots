#!/usr/bin/env python3
"""A feeder's meals in Today, in isolated, offscreen Quickshell (tests/shell_harness.py): from the feeder's
next-meal sensor in Home Assistant (its attribute `meals`), each meal of the day is an item at its time with
its grams, done once given, red when the feeder failed it and amber when skipped; the next one still to give is
the Today pill's time when nothing comes before it; with no plan (the sensor unavailable) the meals go and the
whole day's grams come back.
Run with: python3 tests/run.py cat_meals
"""
import datetime
import json
import shutil
import unittest

from shell_harness import ShellHarnessTest, SOURCE

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    function say(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
    function entries() {
        return Agenda.entries.map(entry => [entry.kind, entry.title, entry.label, entry.muted ?? false,
            String(entry.dotColor ?? "transparent") === String(Appearance.colors.colError) ? "error"
                : String(entry.dotColor ?? "transparent") === String(Tokens.color.warning) ? "warning" : ""]);
    }
    function meal(minutes, grams, status, dispensed) {
        const at = new Date(DateTime.clock.date.getTime() + minutes * 60000);
        return { time: at.toISOString(), grams: grams, dispensed: dispensed, status: status };
    }
    Timer {
        interval: 2500
        running: Config.ready && ForkConfig.ready // It reads the fork's settings, which load on first use
        onTriggered: {
            Vikunja.list = [];
            GoogleCalendar.load.succeed({});
            const plan = [harnessRoot.meal(-15, 20, "pending", true), harnessRoot.meal(-10, 15, "error", false),
                harnessRoot.meal(-5, 10, "skipped", false), harnessRoot.meal(5, 20, "pending", false),
                harnessRoot.meal(10, 25, "cancelled", false), harnessRoot.meal(15, 20, "pending", false)];
            plan[3].time = new Date(new Date(plan[3].time).getTime() + 3600000).toISOString().replace("Z", "+01:00");
            HomeAssistant.load.succeed({ "sensor.dispensed": { state: "20" }, "sensor.planned": { state: "110" },
                "sensor.feeder_next_meal": { state: plan[3].time, meals: plan } });
            harnessRoot.say("meals", harnessRoot.entries());
            harnessRoot.say("next", [Agenda.next?.title ?? null, Agenda.next?.label ?? null]);
            harnessRoot.say("clock", Qt.formatDateTime(new Date(DateTime.clock.date.getTime() + 5 * 60000), Config.options.time.format));
            harnessRoot.say("later clock", Qt.formatDateTime(new Date(DateTime.clock.date.getTime() + 15 * 60000), Config.options.time.format));
            HomeAssistant.load.succeed({ "sensor.dispensed": { state: "20" }, "sensor.planned": { state: "110" },
                "sensor.feeder_next_meal": { state: "unavailable", meals: plan } });
            harnessRoot.say("no plan", harnessRoot.entries());
            HomeAssistant.load.succeed({ "sensor.dispensed": { state: "20" }, "sensor.planned": { state: "110" },
                "sensor.feeder_next_meal": { state: "unknown", meals: plan } });
            harnessRoot.say("no next", harnessRoot.entries());
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class CatMealsTest(ShellHarnessTest):
    SHELL = HARNESS
    CONFIG = {'bar': {'homeAssistant': {'foodDispensed': 'sensor.dispensed', 'foodPlanned': 'sensor.planned',
                                        'nextMeal': 'sensor.feeder_next_meal'}}}

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))

    def run_once(self):
        now = datetime.datetime.now()
        if not 25 <= now.hour * 60 + now.minute <= 24 * 60 - 25:
            self.skipTest('The meals are minutes around now and would fall on another day')
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}

    def test_each_meal_is_an_item_at_its_time_with_its_grams(self):
        meals = [entry for entry in self.values['meals'] if entry[0] == 'meal']
        self.assertEqual([[title, label, muted, dot] for _, title, label, muted, dot in meals], [
            ["Meal · 20 g", 'Given', True, ''],
            ["Meal · 15 g", 'Failed', False, 'error'],
            ["Meal · 10 g", 'Skipped', False, 'warning'],
            ["Meal · 20 g", self.values['clock'], False, ''],
            ["Meal · 25 g", 'Cancelled', True, ''],
            ["Meal · 20 g", self.values['later clock'], False, ''],
        ])

    def test_the_meals_stand_for_the_days_grams(self):
        self.assertNotIn('food', [entry[0] for entry in self.values['meals']])

    def test_the_next_meal_to_give_is_the_pills_time(self):
        self.assertEqual(self.values['next'], ["Meal · 20 g", self.values['clock']])

    def test_with_no_plan_the_meals_go_and_the_days_grams_come_back(self):
        self.assertEqual([entry[:3] for entry in self.values['no plan']], [['food', 'Fed', '20 / 110 g']])

    def test_with_no_meal_left_to_give_the_days_meals_stay(self):
        self.assertEqual([entry[2] for entry in self.values['no next'] if entry[0] == 'meal'][:3], ['Given', 'Failed', 'Skipped'])


class ConfiguredMealLabelsTest(CatMealsTest):
    """homeAssistant.mealLabel and fedLabel name the meals and the day's food in place of the defaults."""
    CONFIG = {'bar': {'homeAssistant': {**CatMealsTest.CONFIG['bar']['homeAssistant'],
                                        'mealLabel': 'Breakfast bowl', 'fedLabel': 'Food so far'}}}

    def test_each_meal_is_an_item_at_its_time_with_its_grams(self):
        titles = [entry[1] for entry in self.values['meals'] if entry[0] == 'meal']
        self.assertEqual(titles, ['Breakfast bowl · 20 g', 'Breakfast bowl · 15 g', 'Breakfast bowl · 10 g',
                                  'Breakfast bowl · 20 g', 'Breakfast bowl · 25 g', 'Breakfast bowl · 20 g'])

    def test_the_next_meal_to_give_is_the_pills_time(self):
        self.assertEqual(self.values['next'], ['Breakfast bowl · 20 g', self.values['clock']])

    def test_with_no_plan_the_meals_go_and_the_days_grams_come_back(self):
        self.assertEqual([entry[:3] for entry in self.values['no plan']], [['food', 'Food so far', '20 / 110 g']])


if __name__ == '__main__':
    unittest.main()
