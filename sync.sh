#!/bin/sh

target="pi@ted-e.local"

set -ex

ssh ${target} 'pmount `/usr/sbin/findfs LABEL=CIRCUITPY` CIRCUITPY'

mv -f boot_out.txt boot_out.old || true
rsync ${target}:/media/CIRCUITPY/boot_out.txt $(pwd)/ || echo "No boot_out.txt"
rsync --exclude=.\* --exclude=.\*/ --exclude=Archive/ --delete --delete-before -avC $(pwd)/ ${target}:/media/CIRCUITPY/

ssh ${target} pumount /media/CIRCUITPY/
