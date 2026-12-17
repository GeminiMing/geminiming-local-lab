ARG BASE=geminiming-standalone:gui-deps-1
FROM ${BASE}
USER root
RUN localedef -i en_US -f UTF-8 en_US.UTF-8
RUN install -d -o lab -g lab -m 0700 /run/egress /run/view
COPY --chmod=0444 policies.json /usr/share/firefox-esr/distribution/policies.json
COPY --chmod=0555 claude-desktop /usr/local/bin/claude-desktop
COPY --chmod=0555 start.sh viewer.py gate.py /opt/lab/
USER lab
WORKDIR /home/lab
ENTRYPOINT ["/bin/bash","/opt/lab/start.sh"]
