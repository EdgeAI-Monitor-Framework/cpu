#!/usr/bin/env python3
import argparse
import threading
import pexpect
import time
import glob
import os
import sys
from log_watcher import MLPerfLogWatcher
from monitor import Monitor
from exporter import Exporter


def parse_args():

    parser = argparse.ArgumentParser(
        description="EdgeAI-Monitor Wrapper"
    )

    parser.add_argument(
        "--idle",
        type=int,
        default=30,
        help="Idle measurement before benchmark (seconds)"
    )

    parser.add_argument(
        "--cooldown",
        type=int,
        default=20,
        help="Cool-down measurement after benchmark (seconds)"
    )

    parser.add_argument(
        "--interval",
        type=float,
        default=1.0,
        help="Sampling interval (seconds)"
    )

    parser.add_argument(
        "--csv",
        default="trace.csv",
        help="CSV output filename"
    )

    parser.add_argument(
        "--json",
        default="trace.json",
        help="JSON output filename"
    )

    parser.add_argument(
        "--cmd",
        nargs=argparse.REMAINDER,
        required=True,
        help="MLPerf Inference Docker launch command"
    )

    return parser.parse_args()


def get_mlperf_logs():

    pattern = (
        "/home/*/MLC/repos/local/cache/**/"
        "valid_results/**/"
        "resnet50/**/"
        "offline/performance/run_*/"
        "mlperf_log_detail.txt"
    )

    logs = glob.glob(
        pattern,
        recursive=True
    )

    return logs


def get_log_mtime(log_path):

    try:
        return os.path.getmtime(log_path)
    except OSError:
        return 0


def snapshot_mlperf_logs():

    logs = get_mlperf_logs()

    snapshot = {}

    for log in logs:

        try:

            snapshot[log] = os.path.getmtime(log)

        except OSError:

            pass

    return snapshot


def find_new_mlperf_log(
    old_snapshot,
    timeout=180
):

    print(
        "\n[Wrapper] Searching for new MLPerf Inference "
        "performance log..."
    )

    start = time.time()

    while True:

        logs = get_mlperf_logs()

        candidates = []

        for log in logs:

            try:

                current_mtime = os.path.getmtime(log)

            except OSError:

                continue

            old_mtime = old_snapshot.get(log)

            if old_mtime is None:

                candidates.append(log)

            elif current_mtime > old_mtime:

                candidates.append(log)

        if candidates:

            newest = max(
                candidates,
                key=get_log_mtime
            )

            print(
                "\n[Wrapper] New MLPerf Inference performance log found:"
            )

            print(newest)

            return newest

        if time.time() - start > timeout:

            print(
                "\nError: Timeout while waiting for "
                "new MLPerf Inference performance log."
            )

            print(
                "\nExisting MLPerf Inference logs:"
            )

            for log in sorted(
                get_mlperf_logs(),
                key=get_log_mtime
            ):

                print(
                    f"  {get_log_mtime(log):.3f}  {log}"
                )

            return None

        time.sleep(0.5)


def wait_for_docker_prompt(child):

    print(
        "\n[Wrapper] Waiting for MLPerf Inference Docker interactive shell..."
    )

    try:

        child.expect(
            r"ubuntu@[^:\r\n]+:~\$",
            timeout=1800
        )

        print(
            "\n[Wrapper] Docker interactive shell detected."
        )

        return True

    except pexpect.TIMEOUT:

        print(
            "\nError: Docker shell prompt was not detected."
        )

        return False

    except pexpect.EOF:

        print(
            "\nError: Docker process terminated "
            "before shell prompt appeared."
        )

        return False


def wait_for_shell_prompt(child):

    print(
        "\n[Wrapper] Waiting for MLPerf Inference command "
        "to return to Docker shell..."
    )

    try:

        child.expect(
            r"ubuntu@[^:\r\n]+:~\$",
            timeout=None
        )

        print(
            "\n[Wrapper] MLPerf command returned "
            "to Docker shell."
        )

        return True

    except pexpect.EOF:

        print(
            "\nError: Docker shell exited unexpectedly."
        )

        return False

    except pexpect.TIMEOUT:

        print(
            "\nError: Timeout waiting for Docker shell."
        )

        return False


def exit_docker(child):

    print(
        "\n[Wrapper] Exiting Docker container..."
    )

    try:

        child.sendline("exit")

        child.expect(
            pexpect.EOF,
            timeout=30
        )

        print(
            "\n[Wrapper] Docker container exited."
        )

    except pexpect.TIMEOUT:

        print(
            "\nWarning: Docker did not exit normally."
        )

        child.close(
            force=True
        )

    except pexpect.EOF:

        pass


def main():

    args = parse_args()
# for presentaion purpose
    print("." * 80)
    print("EdgeAI-Monitor Framework")
    print("." * 80)

    print(
        "\nDocker launch command:"
    )

    print(
        " ".join(args.cmd) # list
    )

    monitor = Monitor(
        interval=args.interval # monitoring object and no start of monitoring 
    )

    monitor_thread = threading.Thread( #make a saperate thread for monitoing
        target=monitor.run,
        daemon=True
    )

    print(
        "\nIdle measurement..."
    )

    monitor.set_state(
        "idle"
    )

    monitor_thread.start()

    time.sleep(
        args.idle
    )

    print(
        "\n[Wrapper] Taking snapshot of existing "
        "MLPerf Inference performance logs..."
    )

    old_log_snapshot = snapshot_mlperf_logs()

    print(
        f"[Wrapper] Existing performance logs: "
        f"{len(old_log_snapshot)}"
    )

    print(
        "\nLaunching MLPerf Inference Docker container..."
    )

    monitor.set_state(
        "preparation"
    )

    docker_cmd = " ".join(
        args.cmd
    )

    print(
        "\nStarting:"
    )

    print(
        docker_cmd
    )

    try:

        child = pexpect.spawn(
            docker_cmd,
            encoding="utf-8",
            timeout=None
        )

    except Exception as e:

        print(
            "\nError: Could not start Docker:"
        )

        print(e)

        monitor.stop()
        monitor_thread.join()

        sys.exit(1)

    child.logfile = sys.stdout

    if not wait_for_docker_prompt(
        child
    ):

        child.close(
            force=True
        )

        monitor.stop()
        monitor_thread.join()

        sys.exit(1)

    performance_cmd = (
        "mlcr "
        "run-mlperf,inference,_full,_r5.1-dev,"
        "_performance-only "
        "--model=resnet50 "
        "--implementation=reference "
        "--framework=tensorflow "
        "--category=edge "
        "--scenario=Offline "
        "--execution_mode=valid "
        "--device=cpu "
        "--quiet "
        "--threads=22"
    )

    print(
        "\n"
        + "." * 43
    )

    print(
        "Starting MLPerf Inference performance-only benchmark"
    )

    print(
        "Inside Docker container"
    )

    print(
        "." * 43
    )

    print(
        "\nCommand:"
    )

    print(
        performance_cmd
    )

    child.sendline(
        performance_cmd
    )

    print(
        "\n[Wrapper] Performance-only command sent "
        "to Docker."
    )

    log_path = find_new_mlperf_log(
        old_log_snapshot,
        timeout=3000
    )

    if log_path is None:

        print(
            "\nError: Could not find the new MLPerf Inference"
            "performance log."
        )

        print(
            "\nThe MLPerf Inference process may still be running."
        )

        print(
            "You can check with:"
        )

        print(
            "ps aux | grep -E "
            "'mlcr|mlperf|loadgen' | grep -v grep"
        )

        exit_docker(
            child
        )

        monitor.stop()
        monitor_thread.join()

        sys.exit(1)

    print(
        "\n[Wrapper] Starting MLPerf Inference log watcher..."
    )

    watcher = MLPerfLogWatcher(
        monitor,
        log_path
    )

    watcher.process_start_time = time.time()

    watcher_thread = threading.Thread(
        target=watcher.run,
        daemon=True
    )

    watcher_thread.start()

    print(
        "\n[Wrapper] MLPerf Inference log watcher started."
    )

    print(
        "\n[Wrapper] Waiting for MLPerf Inference LoadGen "
        "benchmark start..."
    )

    start_wait = time.time()

    while not watcher.benchmark_started:

        if time.time() - start_wait > 300:

            print(
                "\nError: Timeout waiting for "
                "MLPerf Inference benchmark start."
            )

            break

        time.sleep(
            0.2
        )

    if watcher.benchmark_started:

        print(
            "\n[Wrapper] MLPerf Inference benchmark is running."
        )

        print(
            f"[Wrapper] benchmark_start = "
            f"{watcher.benchmark_start}"
        )

    print(
        "\n[Wrapper] Waiting for MLPerf Inference LoadGen "
        "benchmark to finish..."
    )

    finish_wait = time.time()

    while not watcher.benchmark_finished:

        if time.time() - finish_wait > 1800:

            print(
                "\nError: Timeout waiting for "
                "MLPerf Inference benchmark completion."
            )

            break

        time.sleep(
            0.2
        )

    if watcher.benchmark_finished:

        print(
            "\n[Wrapper] MLPerf Inference benchmark finished."
        )

        print(
            f"[Wrapper] benchmark_end = "
            f"{watcher.benchmark_end}"
        )

        if (
            watcher.benchmark_start is not None
            and
            watcher.benchmark_end is not None
        ):

            print(
                f"[Wrapper] benchmark duration = "
                f"{watcher.benchmark_end - watcher.benchmark_start:.6f} s"
            )

    else:

        print(
            "\nWarning: MLPerf Inference benchmark completion "
            "was not detected."
        )


    wait_for_shell_prompt(
        child
    )


    watcher.stop()

    watcher_thread.join(
        timeout=3
    )


    benchmark_start = (
        watcher.benchmark_start
    )

    benchmark_end = (
        watcher.benchmark_end
    )

    exit_docker(
        child
    )


    monitor.set_state(
        "cooldown"
    )

    print(
        "\nCool-down measurement..."
    )

    time.sleep(
        args.cooldown
    )

    monitor.stop()

    monitor_thread.join()

    print(
        "\n"
        + "-" * 43
    )

    print(
        "EdgeAI-Monitor synchronization result"
    )

    print(
        "-" * 43
    )

    print(
        f"benchmark_start = "
        f"{benchmark_start}"
    )

    print(
        f"benchmark_end   = "
        f"{benchmark_end}"
    )

    if (
        benchmark_start is None
        or
        benchmark_end is None
    ):

        print(
            "\nERROR: Benchmark timestamps "
            "are missing."
        )

        print(
            "CSV/JSON export was NOT performed."
        )

        sys.exit(1)

    exporter = Exporter(
        csv_file=args.csv,
        json_file=args.json
    )

    exporter.save(
        monitor.samples,
        benchmark_start,
        benchmark_end
    )

    print()

    print(
        "-" * 43
    )

    print(
        "Finished"
    )

    print(
        "-" * 53
    )

    print(
        "Return code : 0"
    )

    print(
        f"Samples     : "
        f"{len(monitor.samples)}"
    )

    print(
        f"CSV         : "
        f"{args.csv}"
    )

    print(
        f"JSON        : "
        f"{args.json}"
    )

    print(
        f"Benchmark duration : "
        f"{benchmark_end - benchmark_start:.6f} s"
    )


if __name__ == "__main__":
    main()
