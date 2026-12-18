from __future__ import annotations

from dataclasses import dataclass

from core.config import settings
from core.dispatcher import CommandDispatcher, build_dispatcher
from core.gpu_worker.client import get_gpu_worker_client
from core.legacy_schema import drop_removed_module_tables
from core.lifecycle.services import OnDemandService, ServiceRegistry
from core.message_bus import MessageBus, message_bus
from core.telegram_notifier import TelegramNotifier
from core.voice.announcements import ReminderAnnouncer
from core.voice.critical_reminder import CriticalReminderHandler
from core.voice.pipeline import VoiceAssistantLoop
from core.voice.proactive_announcer import ProactiveAnnouncer
from modules.ai_bridge import register_commands as register_ai_bridge_commands
from modules.blender_control import register_commands as register_blender_control_commands
from modules.board_games import register_commands as register_board_games_commands
from modules.calendar import register_commands as register_calendar_commands
from modules.calendar.events import ReminderDue
from modules.calendar.notifier import ReminderChecker
from modules.cmd_executor import register_commands as register_cmd_executor_commands
from modules.code_analysis import register_commands as register_code_analysis_commands
from modules.crm_transcribe import register_commands as register_crm_transcribe_commands
from modules.custom_commands import register_commands as register_custom_commands_commands
from modules.database_backups.service import apply_pending_restore, recover_damaged_databases
from modules.delayed_execution import register_commands as register_delayed_execution_commands
from modules.delayed_execution.events import DelayedCommandFinished
from modules.delayed_execution.notification_adapter import (
    send_desktop_notification as send_delayed_desktop_notification,
)
from modules.delayed_execution.scheduler import DelayedCommandRunner
from modules.discussion_mode import register_commands as register_discussion_commands
from modules.figma_control import register_commands as register_figma_control_commands
from modules.files import register_commands as register_files_commands
from modules.gesture_control import gesture_controller
from modules.gesture_control import register_commands as register_gesture_control_commands
from modules.gesture_control.events import GestureAnnouncement
from modules.gmail import register_commands as register_gmail_commands
from modules.gmail.poller import GmailPoller
from modules.hardware_adaptive import command_classifier
from modules.hardware_adaptive import register_commands as register_hardware_adaptive_commands
from modules.hardware_adaptive.events import HardwareAlertRaised
from modules.hardware_adaptive.system_monitor import HardwareMonitor
from modules.image_generation import register_commands as register_image_generation_commands
from modules.media import register_commands as register_media_commands
from modules.media_control import register_commands as register_media_control_commands
from modules.meeting_recorder.processor import RecordingProcessor
from modules.meeting_recorder.transcriber_worker import RecordingTranscriber
from modules.messaging import register_commands as register_messaging_commands
from modules.messaging.snooze_checker import SnoozeChecker
from modules.office_access import register_commands as register_office_access_commands
from modules.office_excel import register_commands as register_office_excel_commands
from modules.office_impress import register_commands as register_office_impress_commands
from modules.office_notes import register_commands as register_office_notes_commands
from modules.office_writer import register_commands as register_office_writer_commands
from modules.password_manager import register_commands as register_password_manager_commands
from modules.plugin_agent import register_commands as register_plugin_agent_commands
from modules.plugin_agent.events import PluginCandidateReadyForReview
from modules.plugin_agent.hot_reload import PluginHotReloader
from modules.plugin_agent.plugin_loader import load_plugins
from modules.plugin_agent.promotion_worker import GapPromotionWorker
from modules.power_management.gpu_worker_link import link_gpu_worker
from modules.power_management.service import get_power_service
from modules.search import register_commands as register_search_commands
from modules.software_installer import register_commands as register_software_installer_commands
from modules.software_installer.events import SoftwareInstallFinished
from modules.spotify_control import register_commands as register_spotify_control_commands
from modules.task_orchestrator import register_commands as register_task_orchestrator_commands
from modules.telegram_userbot.outbound_poller import TelegramOutboundPoller
from modules.text_editing import register_commands as register_text_editing_commands
from modules.timer import register_commands as register_timer_commands
from modules.timer.events import TimerFired
from modules.timer.notification_adapter import send_desktop_notification as send_timer_desktop_notification
from modules.ui_automation import register_commands as register_ui_automation_commands
from modules.ui_control import register_commands as register_ui_control_commands
from modules.user_profile import register_commands as register_user_profile_commands
from modules.weather import register_commands as register_weather_commands
from modules.wordpress_bridge import register_commands as register_wordpress_bridge_commands
from modules.youtube_control import register_commands as register_youtube_control_commands


@dataclass
class Composed:
    """Everything core/main.py's FastAPI app needs a handle on. Building
    this in one place (rather than each module constructing its own
    eager-at-import-time or lazy-on-first-call singleton) is this app's
    composition root — see
    https://www.cosmicpython.com/book/chapter_13_dependency_injection.html.
    Some singletons still legitimately live inside their module (e.g.
    ai_bridge's Playwright browser sessions) since
    they're genuinely long-lived adapter state, not something the
    composition root needs to reach into; what's composed here is
    specifically the cross-module wiring — the dispatcher, the voice loop,
    and the message-bus subscriptions that connect one module's events to
    another module's reactions."""

    dispatcher: CommandDispatcher
    voice_loop: VoiceAssistantLoop
    services: ServiceRegistry


VOICE_LOOP_SERVICE = "voice_loop"
TELEGRAM_OUTBOUND_SERVICE = "telegram_outbound_poller"


def build_services(dispatcher: CommandDispatcher, voice_loop: VoiceAssistantLoop, bus: MessageBus) -> ServiceRegistry:
    gpu_worker = get_gpu_worker_client()
    services = ServiceRegistry()
    services.register(VOICE_LOOP_SERVICE, voice_loop, autostart=False)
    services.register("reminder_checker", ReminderChecker(bus=bus))
    services.register("delayed_command_runner", DelayedCommandRunner(dispatcher, bus=bus))
    services.register("hardware_monitor", HardwareMonitor(bus=bus))
    services.register("recording_processor", RecordingProcessor())
    services.register("recording_transcriber", RecordingTranscriber())
    services.register("messaging_snooze_checker", SnoozeChecker(bus=bus))
    services.register("gmail_poller", GmailPoller(bus=bus))
    services.register("plugin_gap_promotion", GapPromotionWorker())
    services.register("plugin_hot_reload", PluginHotReloader())
    services.register(TELEGRAM_OUTBOUND_SERVICE, TelegramOutboundPoller(), autostart=False)
    services.register(
        "gesture_controller",
        OnDemandService(gesture_controller.is_active, gesture_controller.stop, gesture_controller.last_error),
        autostart=False,
    )
    services.register(
        "gpu_worker", OnDemandService(lambda: gpu_worker.status().running, gpu_worker.stop), autostart=False
    )
    return services


def compose(bus: MessageBus = message_bus) -> Composed:
    apply_pending_restore()
    recover_damaged_databases()
    drop_removed_module_tables(settings.db_path)
    link_gpu_worker(get_power_service(), get_gpu_worker_client())
    dispatcher = build_dispatcher(settings.confirmation_ttl_seconds)
    voice_loop = VoiceAssistantLoop(dispatcher)

    command_classifier.warm_up()

    register_files_commands(dispatcher)
    register_custom_commands_commands(dispatcher)
    register_figma_control_commands(dispatcher)
    register_blender_control_commands(dispatcher)
    register_office_writer_commands(dispatcher)
    register_office_excel_commands(dispatcher)
    register_office_impress_commands(dispatcher)
    register_office_access_commands(dispatcher)
    register_office_notes_commands(dispatcher)
    register_gmail_commands(dispatcher)
    register_board_games_commands(dispatcher)
    register_crm_transcribe_commands(dispatcher)
    register_ai_bridge_commands(dispatcher)
    register_search_commands(dispatcher)
    register_weather_commands(dispatcher)
    register_calendar_commands(dispatcher)
    register_cmd_executor_commands(dispatcher)
    register_code_analysis_commands(dispatcher)
    register_user_profile_commands(dispatcher)
    register_password_manager_commands(dispatcher)
    register_plugin_agent_commands(dispatcher)
    register_ui_control_commands(dispatcher)
    register_hardware_adaptive_commands(dispatcher)
    register_image_generation_commands(dispatcher)
    register_media_commands(dispatcher)
    register_ui_automation_commands(dispatcher)
    register_messaging_commands(dispatcher)
    register_wordpress_bridge_commands(dispatcher)
    register_timer_commands(dispatcher)
    register_text_editing_commands(dispatcher)
    register_youtube_control_commands(dispatcher)
    register_spotify_control_commands(dispatcher)
    register_media_control_commands(dispatcher)
    register_task_orchestrator_commands(dispatcher)
    register_software_installer_commands(dispatcher)
    register_delayed_execution_commands(dispatcher)
    register_discussion_commands(dispatcher, voice_loop)
    register_gesture_control_commands(dispatcher)
    load_plugins()

    announcer = ReminderAnnouncer(voice_loop)
    bus.subscribe(ReminderDue, announcer.handle)
    critical_reminder_handler = CriticalReminderHandler(voice_loop)
    bus.subscribe(ReminderDue, critical_reminder_handler.handle)

    proactive_announcer = ProactiveAnnouncer(voice_loop)
    bus.subscribe(HardwareAlertRaised, proactive_announcer.handle)
    bus.subscribe(TimerFired, proactive_announcer.handle)
    bus.subscribe(TimerFired, send_timer_desktop_notification)
    bus.subscribe(DelayedCommandFinished, proactive_announcer.handle)
    bus.subscribe(DelayedCommandFinished, send_delayed_desktop_notification)
    bus.subscribe(SoftwareInstallFinished, proactive_announcer.handle)
    bus.subscribe(GestureAnnouncement, proactive_announcer.handle)

    telegram_notifier = TelegramNotifier()
    bus.subscribe(ReminderDue, telegram_notifier.handle_reminder)
    bus.subscribe(HardwareAlertRaised, telegram_notifier.handle_hardware_alert)
    bus.subscribe(PluginCandidateReadyForReview, telegram_notifier.handle_plugin_candidate)

    return Composed(
        dispatcher=dispatcher,
        voice_loop=voice_loop,
        services=build_services(dispatcher, voice_loop, bus),
    )
