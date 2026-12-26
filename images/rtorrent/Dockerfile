# Vanilla (rakshasa) rTorrent from Alpine's community repo, replacing the
# unmaintained jesec/rtorrent fork. Built + published by CI (see
# .gitlab/rtorrent-image.gitlab-ci.yml); the rtorrent deployment pins the
# resulting registry digest.
# renovate: datasource=docker depName=public.ecr.aws/docker/library/alpine
FROM public.ecr.aws/docker/library/alpine:3.22@sha256:49340b346798875b5592e5d420241f2f9cfba5f47e62ebb1446a1b34734e898f
RUN apk add --no-cache rtorrent
ENTRYPOINT ["rtorrent"]
