#!/usr/bin/env bash
# Copy this folder to your new-here Sprite, but leave its diary alone: ./copy.sh ORG
tar cz --exclude=.git --exclude=__pycache__ --exclude=./docs/data . | ssh "new-here--default--${1:?Which organisation?}@sprites.dev" 'mkdir -p ~/new-here && tar xz -C ~/new-here'
