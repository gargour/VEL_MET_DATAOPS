FROM golang:1.23.6-alpine AS build

ARG MINIO_RELEASE=RELEASE.2025-02-07T23-21-09Z
ARG MC_RELEASE=RELEASE.2025-02-08T19-14-21Z

RUN apk add --no-cache ca-certificates git
ENV CGO_ENABLED=0

RUN go install -trimpath -ldflags "-s -w -X github.com/minio/minio/cmd.ReleaseTag=${MINIO_RELEASE}" \
    github.com/minio/minio@${MINIO_RELEASE} && \
    go install -trimpath github.com/minio/mc@${MC_RELEASE}

FROM alpine:3.21

RUN apk add --no-cache ca-certificates curl
COPY --from=build /go/bin/minio /usr/local/bin/minio
COPY --from=build /go/bin/mc /usr/local/bin/mc

EXPOSE 9000 9001
VOLUME ["/data"]
ENTRYPOINT ["minio"]
CMD ["server", "/data", "--console-address", ":9001"]
