# Python 3

import urllib.request, urllib.parse, urllib.error
import urllib.request, urllib.error, urllib.parse
import json
import sys
import argparse

'''
CNAME reporting
Create tab separated file for each rerquested platform (adn, wpc, wac) with all cnames and corresponding origin directory

Invocation CNAME_list_3 -f <Destination path> -a <Account Hex-ID> -p <comma-separated list of platfroms>

'''

# Change account Hex below:
#AN = '2BE4'
# Change Authorization token below:
ATok = 'TOK:b50b7868-ddb0-47cf-af3f-2a6fbd42f42a'

def name_list(AN, command, results_file_name):
        rfile = open(results_file_name,'w')


        api_host='https://api.edgecast.com/v2/mcc/customers/'

        url = api_host+AN+command
        headers = {'Authorization' : ATok, 'Accept' : 'application/json' , 'Content-Type' : 'application/json', 'Host' : 'api.edgecast.com'}
        data = None

        req = urllib.request.Request(url,data,headers)

    #print 'Request: ', req.get_full_url(), '\nData:   ', req.has_data(), '\nHeaders:', req.header_items(), '\n'

        try: response = urllib.request.urlopen(req)
        except urllib.error.HTTPError as error:
                print('HTTP Error: ', error)
                rfile.close()
                return(-1)
        except urllib.error.URLError as e:
                resp = e.read()
                print('URL Error: ', e.code)
                rfile.close()
                return(-1)

        print('Response code:', response.getcode(), '\n')



        if response.getcode() < 300:

                resp_data = response.read()

                try: js = json.loads(resp_data)
                except: js = None

                if js != None:
#                    output = 'AN ', AN, ' :\n'+json.dumps(js, indent=4)
#                    print(output)

                    rfile.write('Hostname\tOrigin Directory\n')

                    for jsname in js:
                        rfile.write(jsname["Name"])
                        rfile.write('\t')
                        rfile.write(jsname["OriginString"])
                        rfile.write('\n')

        rfile.close()
        return(0)


def main(args):
    ap = argparse.ArgumentParser(description='cname reporter')
    ap.add_argument('-f', '--folder', help='path for report files')
    ap.add_argument('-a', '--AN', help='account HexID')
    ap.add_argument('-p', '--platforms', help='comma-separated list of platfroms to report(default adn,wac,wpc)',
                    default='adn,wac,wpc')

    opts = ap.parse_args(args)
    if opts.AN:
            AN = opts.AN
            if opts.folder:
                    results_file_prefix = opts.folder+'/AN_'+AN+'_'
                    rep_platforms = opts.platforms.split(',')
                    for platform in rep_platforms:
                            if platform == 'adn':
                                    command = '/cnames/adn'
                                    results_file_name = results_file_prefix+'ADN_cnames_list.txt'
                            elif  platform == 'wac':
                                    command = '/cnames/httpsmall'
                                    results_file_name = results_file_prefix+'WAC_cnames_list.txt'
                            elif   platform == 'wpc':
                                    command = '/cnames/httplarge'
                                    results_file_name = results_file_prefix+'WPC_cnames_list.txt'

                            print ('Creating ', results_file_name)
                            name_list(AN, command, results_file_name)
    print('Completed\n')

if __name__ == '__main__':
    main(sys.argv[1:])
