ARG BASE=geminiming-standalone:gui-deps-1
FROM ${BASE}
USER root
RUN localedef -i en_US -f UTF-8 en_US.UTF-8
COPY --chmod=0555 start.sh viewer.py /opt/lab/
USER lab
WORKDIR /home/lab
ENTRYPOINT ["/bin/bash","/opt/lab/start.sh"]
