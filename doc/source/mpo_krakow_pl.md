# MPO Kraków

Support for schedules provided by [MPO Kraków](https://harmonogram.mpo.krakow.pl/), serving Kraków, Poland.

## Configuration via configuration.yaml

```yaml
waste_collection_schedule:
    sources:
    - name: mpo_krakow_pl
      args:
        street_name: Street (Ulica)
        building_number: Number (Numer)
```

### Configuration Variables

**street_name**  
*(String) (required)* Street name as shown on <https://harmonogram.mpo.krakow.pl>, e.g. `Tadeusza Romanowicza`. The `ul.` prefix and first name can be left out, but use the full name if several streets match.

**building_number**  
*(String) (required)* Building number as shown on <https://harmonogram.mpo.krakow.pl>, e.g. `1` or `40 d`. The property type can be added, e.g. `1 DM`, but is only needed if several properties share the same number.

## Example

```yaml
waste_collection_schedule:
    sources:
    - name: mpo_krakow_pl
      args:
        street_name: Tadeusza Romanowicza
        building_number: 1 DM
```

## How to get the source argument

Search for your address at <https://harmonogram.mpo.krakow.pl> and select it from the list. For `ul. Tadeusza Romanowicza 1`, use `Tadeusza Romanowicza` as `street_name` and `1` as `building_number`.
