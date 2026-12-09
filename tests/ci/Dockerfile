# Debian 13 with systemd as PID 1 - the system install.sh is written for (Raspberry Pi OS "Trixie").
FROM debian:trixie
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
      systemd systemd-sysv dbus sudo cron curl ca-certificates iproute2 git python3 python3-venv procps kmod gnupg \
    && rm -rf /var/lib/apt/lists/* \
    && useradd -m -s /bin/bash admin && echo "admin ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/admin
STOPSIGNAL SIGRTMIN+3
CMD ["/sbin/init"]
